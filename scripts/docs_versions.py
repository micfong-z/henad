#!/usr/bin/env python3
"""Builds the versioned documentation site and its released versions.

The site at the `site_url` of `zensical.toml` holds one folder per minor release, built at the release's tag, a `latest`
folder holding a copy of the newest release, and a `dev` folder built from `master`. `versions.json` at the root lists
them for the theme's version selector, `versions.css` styles the banner on an outdated version, `versions.js` opens the
selector on a click, `index.html` redirects to `latest/`, and `404.html` sends a path whose first segment names no
version, such as `/henad/guide/app/`, to the same path under `latest/`. The `docs-site` branch keeps the released
folders, and the docs workflow adds the rest at deploy time.

    python3 scripts/docs_versions.py build dev /tmp/dev                 # the working tree, as dev
    python3 scripts/docs_versions.py build 0.4 /tmp/0.4 --ref v0.4.0    # a tag, in a temporary worktree
    python3 scripts/docs_versions.py publish v0.4.1                     # into the docs-site worktree, as 0.4/
    python3 scripts/docs_versions.py assemble ARCHIVE /tmp/dev site     # the whole site, from a docs-site checkout

A build runs `uv run --locked zensical build` in the built tree, with the Zensical that the tree's `uv.lock` pins,
on a copy of the tree's configuration. The script itself needs the standard library alone, like the other scripts
that CI runs with a bare `python3`.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
# Theme override of every versioned build, which fills in the banner on an outdated version.
OVERRIDES = Path(__file__).resolve().parent / "docs-overrides"

# Branch that holds the released folders.
ARCHIVE_BRANCH = "docs-site"
DEV = "dev"
LATEST = "latest"

# Stylesheet and script at the site root that every version loads, so that a change to either needs a deploy and no
# rebuild. The stylesheet colours the banner on an outdated version. The banner's container forces the light scheme,
# and the dark colours key on the scheme of the body. With the script loaded, the version selector opens on a click
# instead of on hover or focus. Its list opens below the button, which stays clickable to close it, and stays out of
# the tab order while it is closed. Without the script, the theme's hover and focus rules still open it.
VERSIONS_CSS = """\
[data-md-component="outdated"] .md-banner {
  background-color: var(--mcs-gray-100);
  border-bottom: 1px solid var(--mcs-gray-200);
  color: var(--mcs-gray-900);
}

[data-md-component="outdated"] .md-banner a {
  color: var(--mcs-orange-700);
}

[data-md-component="outdated"] .md-banner a:is(:hover, :focus) {
  color: var(--mcs-orange-800);
}

[data-md-color-scheme="slate"] [data-md-component="outdated"] .md-banner {
  background-color: var(--mcs-gray-900);
  border-bottom-color: var(--mcs-gray-800);
  color: var(--mcs-gray-100);
}

[data-md-color-scheme="slate"] [data-md-component="outdated"] .md-banner a {
  color: var(--mcs-orange-500);
}

[data-md-color-scheme="slate"] [data-md-component="outdated"] .md-banner a:is(:hover, :focus) {
  color: var(--mcs-orange-300);
}

[data-version-select="click"] .md-version .md-version__list {
  top: 2.2rem;
}

[data-version-select="click"] .md-version .md-version__list,
[data-version-select="click"] .md-version:is(:hover, :focus-within) .md-version__list {
  max-height: 0;
  opacity: 0;
  visibility: hidden;
  animation: none;
  transition: max-height 0ms 0.5s, visibility 0ms 0.5s, opacity 0.25s 0.25s;
}

[data-version-select="click"] .md-version.md-version--open .md-version__list {
  max-height: 10rem;
  opacity: 1;
  visibility: visible;
  transition: max-height 0ms, visibility 0ms, opacity 0.25s;
}
"""

VERSIONS_JS = """\
(function () {
  var OPEN = "md-version--open";

  function close(selector) {
    selector.classList.remove(OPEN);
    var button = selector.querySelector(".md-version__current");
    if (button) button.setAttribute("aria-expanded", "false");
  }

  function closeAll(except) {
    document.querySelectorAll("." + OPEN).forEach(function (selector) {
      if (selector !== except) close(selector);
    });
  }

  document.documentElement.setAttribute("data-version-select", "click");

  // The theme adds the selector once versions.json has loaded, and the listeners sit on the document.
  document.addEventListener("click", function (event) {
    var button = event.target instanceof Element ? event.target.closest(".md-version__current") : null;
    if (!button) {
      closeAll(null);
      return;
    }
    var selector = button.closest(".md-version");
    var open = !selector.classList.contains(OPEN);
    closeAll(selector);
    selector.classList.toggle(OPEN, open);
    button.setAttribute("aria-expanded", String(open));
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    var selector = document.querySelector("." + OPEN);
    if (!selector) return;
    close(selector);
    if (selector.contains(document.activeElement)) selector.querySelector(".md-version__current").focus();
  });

  document.addEventListener("focusin", function (event) {
    var target = event.target instanceof Element ? event.target : null;
    if (target && target.matches(".md-version__current") && !target.hasAttribute("aria-expanded"))
      target.setAttribute("aria-expanded", "false");
    closeAll(target ? target.closest("." + OPEN) : null);
  });
})();
"""

# `0.4`, the folder of a minor release.
RELEASE_FOLDER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
# `v0.4.1`, a release tag. A pre-release tag such as `v0.5.0-rc.1` does not match.
RELEASE_TAG = re.compile(r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


class DocsVersionError(Exception):
    """A build, a publish or an assembly that the script rejects."""


def version_key(version: str) -> tuple[int, ...]:
    """Returns the numeric sort key of a release folder name, so that `0.10` sorts after `0.9`."""
    return tuple(int(part) for part in version.split("."))


def release_folders(archive: Path) -> list[str]:
    """Returns the names of the release folders in `archive`, newest first."""
    names = [entry.name for entry in archive.iterdir() if entry.is_dir() and RELEASE_FOLDER.match(entry.name)]
    return sorted(names, key=version_key, reverse=True)


def tag_minor(tag: str) -> str:
    """Returns the release folder of a release tag, `0.4` for `v0.4.1`.

    Raises `DocsVersionError` for a tag that is no release tag, such as `0.4.1` or `v0.5.0-rc.1`.
    """
    match = RELEASE_TAG.match(tag)
    if match is None:
        raise DocsVersionError(f"`{tag}` is no release tag. A release tag reads `v0.4.1`.")
    return f"{match[1]}.{match[2]}"


def versions_manifest(releases: list[str]) -> list[dict]:
    """Returns the entries of `versions.json`: `dev`, then `releases` in order, the first with the alias `latest`.

    The theme reads mike's format, one object per version with its folder, its title and its aliases.
    """
    entries = [{"version": DEV, "title": DEV, "aliases": []}]
    for index, version in enumerate(releases):
        entries.append({"version": version, "title": version, "aliases": [LATEST] if index == 0 else []})
    return entries


def default_version(releases: list[str]) -> str:
    """Returns the folder that the site root and an unversioned path lead to: `latest`, or `dev` before any release."""
    return LATEST if releases else DEV


def known_segments(manifest: list[dict]) -> list[str]:
    """Returns every folder name of the site's versions, the aliases included."""
    return [name for entry in manifest for name in [entry["version"], *entry["aliases"]]]


def fallback_path(path: str, prefix: str, known: list[str], default: str) -> str | None:
    """Returns the path that the root `404.html` redirects the missing `path` to, or `None` to show the page.

    A path under `prefix` whose first segment is no name in `known` moves under the `default` folder. Any other path
    names a page that does not exist. The script of `not_found_page` makes the same decision in the browser.
    """
    if not path.startswith(prefix):
        return None
    rest = path[len(prefix) :]
    if rest.split("/", 1)[0] in known:
        return None
    return f"{prefix}{default}/{rest}"


def script_json(value: object) -> str:
    """Returns `value` as JSON that is safe inside an HTML `<script>` element."""
    return json.dumps(value).replace("<", "\\u003c")


def index_page(default: str) -> str:
    """Returns the site's root `index.html`, which redirects to the `default` folder."""
    label = "the latest release" if default == LATEST else "the development version"
    target = f"{default}/"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Redirecting</title>
<meta http-equiv="refresh" content="0; url={target}">
<script>location.replace({script_json(target)} + location.search + location.hash)</script>
</head>
<body>
<p><a href="{target}">Go to {label}.</a></p>
</body>
</html>
"""


def not_found_page(site_name: str, prefix: str, known: list[str], default: str) -> str:
    """Returns the site's root `404.html`.

    GitHub Pages serves the page for every missing path. Its script redirects a path from before the versions, as
    `fallback_path` decides, and the page otherwise says that nothing exists at the address.
    """
    label = "the latest release" if default == LATEST else "the development version"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found - {site_name}</title>
<script>
(function () {{
  var prefix = {script_json(prefix)}, known = {script_json(known)}, fallback = {script_json(default)};
  var path = location.pathname;
  if (path.indexOf(prefix) !== 0) return;
  var rest = path.slice(prefix.length);
  if (known.indexOf(rest.split("/")[0]) === -1)
    location.replace(prefix + fallback + "/" + rest + location.search + location.hash);
}})();
</script>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font-family: system-ui, sans-serif; line-height: 1.5; max-width: 40rem; margin: 4rem auto; padding: 0 1rem; }}
</style>
</head>
<body>
<h1>Page not found</h1>
<p>No page exists at this address. <a href="{prefix}{default}/">Go to {label}.</a></p>
</body>
</html>
"""


def toml_key(key: str) -> str:
    """Returns `key` as a quoted TOML key."""
    return toml_value(key)


def toml_value(value: object) -> str:
    """Returns `value` as an inline TOML value.

    Raises `TypeError` for a value of a type that the configuration does not use, such as a date.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        # A JSON string is a TOML basic string once DEL, the one control character JSON leaves bare, is escaped.
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{toml_key(key)} = {toml_value(item)}" for key, item in value.items()) + "}"
    raise TypeError(f"no TOML form for a value of type {type(value).__name__}")


def to_toml(document: dict) -> str:
    """Returns `document` as TOML text, with each top-level table as a section and every value inline.

    Raises `ValueError` when the text does not read back as `document`.
    """
    lines = [f"{toml_key(key)} = {toml_value(value)}" for key, value in document.items() if not isinstance(value, dict)]
    for name, table in document.items():
        if isinstance(table, dict):
            lines.append(f"[{toml_key(name)}]")
            lines += [f"{toml_key(key)} = {toml_value(value)}" for key, value in table.items()]
    text = "\n".join(lines) + "\n"
    if tomllib.loads(text) != document:
        raise ValueError("the patched configuration does not read back as the configuration it was written from")
    return text


def site_base(document: dict) -> str:
    """Returns the `site_url` of the Zensical configuration `document`, ending in `/`.

    Raises `DocsVersionError` when the configuration sets no `site_url`.
    """
    url = document.get("project", document).get("site_url")
    if not url:
        raise DocsVersionError("zensical.toml sets no `site_url`, and the versions need one")
    return url if url.endswith("/") else f"{url}/"


def patch_config(document: dict, version: str, base: str, site_dir: str) -> dict:
    """Returns a copy of the Zensical configuration `document` that builds the docs as `version`.

    The canonical link of every page points at the page under `latest/` of `base`. `extra.version` turns on the
    theme's version selector and its banner on an outdated version, and the override in `scripts/docs-overrides`
    fills the banner in. `extra.scope` is the path of `base`, so that every version keeps its settings in the browser,
    such as the colour scheme, under one key. `site_dir` is the folder, relative to the configuration, that the build
    writes.
    """
    patched = copy.deepcopy(document)
    project = patched.get("project", patched)
    project["site_url"] = f"{base}{LATEST}/"
    project["site_dir"] = site_dir
    extra = project.setdefault("extra", {})
    extra["version"] = {"provider": "mike", "default": LATEST, "alias": True}
    extra["docs_version"] = version
    extra["scope"] = urlsplit(base).path
    theme = project.get("theme", {})
    if isinstance(theme, str):
        theme = {"name": theme}
    theme["custom_dir"] = str(OVERRIDES)
    project["theme"] = theme
    return patched


def localize_not_found(page: str, base: str, version: str) -> str:
    """Returns the text of a version's own `404.html` with its links to `latest/` pointed at `version`.

    The theme writes the 404 page with absolute paths under `site_url`, which every version sets to `latest/`.
    Otherwise the page of an older version loads the styles and the navigation of the newest release.
    """
    path = urlsplit(base).path
    return re.sub(re.escape(f"{path}{LATEST}") + r'(?=[/"])', f"{path}{version}", page)


def git(*arguments: str) -> str:
    """Runs git in the checkout that holds this script and returns its output."""
    return subprocess.run(["git", *arguments], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def read_config(tree: Path) -> dict:
    """Returns the Zensical configuration of `tree`."""
    return tomllib.loads((tree / "zensical.toml").read_text(encoding="utf-8"))


def check_version(version: str) -> None:
    """Checks that `version` names `dev` or a release folder.

    Raises `DocsVersionError` for any other name.
    """
    if version != DEV and not RELEASE_FOLDER.match(version):
        raise DocsVersionError(f"`{version}` is no version. A version reads `{DEV}` or `0.4`.")


def check_destination(destination: Path) -> None:
    """Checks that `destination` is free, as a missing path or an empty folder.

    Raises `DocsVersionError` for a file or a folder that holds anything.
    """
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise DocsVersionError(f"{destination} exists already and is not empty")


def build(version: str, destination: Path, ref: str | None) -> None:
    """Builds the docs as `version` into `destination`, from the working tree or from the commit `ref`.

    A commit builds in a temporary worktree, which is removed afterwards. The build reads a patched copy of the tree's
    `zensical.toml`, written beside it, and the tracked file stays as it is.

    Raises `DocsVersionError` for a bad version, a taken `destination` or an unknown `ref`, and
    `subprocess.CalledProcessError` when git or the build fails.
    """
    check_version(version)
    destination = destination.resolve()
    check_destination(destination)
    base = site_base(read_config(ROOT))

    with tempfile.TemporaryDirectory(prefix="docs-version-") as scratch:
        tree = ROOT
        if ref is not None:
            try:
                commit = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()
            except subprocess.CalledProcessError:
                raise DocsVersionError(f"`{ref}` names no commit") from None
            tree = Path(scratch) / "tree"
            git("worktree", "add", "--detach", str(tree), commit)

        # Zensical takes the configuration's folder as the project root, and the site and the docs sit inside it.
        config = tree / f".zensical-{version}.toml"
        site = tree / f".site-{version}"
        try:
            config.write_text(to_toml(patch_config(read_config(tree), version, base, site.name)), encoding="utf-8")
            command = ["uv", "run", "--locked", "zensical", "build", "--config-file", config.name]
            subprocess.run(command, cwd=tree, check=True)
            not_found = site / "404.html"
            if not_found.is_file():
                text = not_found.read_text(encoding="utf-8")
                not_found.write_text(localize_not_found(text, base, version), encoding="utf-8")
            if destination.exists():
                destination.rmdir()
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(site, destination)
        finally:
            config.unlink(missing_ok=True)
            shutil.rmtree(site, ignore_errors=True)
            if tree != ROOT:
                git("worktree", "remove", "--force", str(tree))


def archive_worktree() -> Path:
    """Returns the worktree that has the `docs-site` branch checked out.

    Raises `DocsVersionError` when no worktree has it.
    """
    path = None
    for line in git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree "))
        elif line == f"branch refs/heads/{ARCHIVE_BRANCH}" and path is not None:
            return path
    raise DocsVersionError(
        f"no worktree has the `{ARCHIVE_BRANCH}` branch checked out. "
        f"Add one with `git worktree add ../henad-{ARCHIVE_BRANCH} {ARCHIVE_BRANCH}`."
    )


def publish(tag: str) -> Path:
    """Builds the release tag `tag` into its minor's folder of the `docs-site` worktree, replacing the folder.

    Returns the folder. Nothing is committed.

    Raises `DocsVersionError` for a tag that is no release tag or does not exist, or when no worktree has the
    branch, and `subprocess.CalledProcessError` when the build fails.
    """
    minor = tag_minor(tag)
    try:
        git("rev-parse", "--verify", "--quiet", f"refs/tags/{tag}")
    except subprocess.CalledProcessError:
        raise DocsVersionError(f"no tag is named `{tag}`") from None
    target = archive_worktree() / minor

    with tempfile.TemporaryDirectory(prefix="docs-publish-") as scratch:
        built = Path(scratch) / minor
        build(minor, built, tag)
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(built, target)
    return target


def assemble(archive: Path, dev: Path, destination: Path) -> list[dict]:
    """Assembles the whole site into `destination` from the release folders of `archive` and the `dev` build.

    The newest release is copied twice, as itself and as `latest`, and the root gets `versions.json`, `versions.css`,
    `versions.js`, `index.html`, `404.html` and the newest release's `sitemap.xml`. Returns the entries of
    `versions.json`.

    Raises `DocsVersionError` when `archive` or `dev` is missing or `destination` is taken.
    """
    for folder in (archive, dev):
        if not folder.is_dir():
            raise DocsVersionError(f"{folder} is no folder")
    check_destination(destination)
    document = read_config(ROOT)
    base = site_base(document)
    site_name = document.get("project", document).get("site_name", "")

    releases = release_folders(archive)
    destination.mkdir(parents=True, exist_ok=True)
    for version in releases:
        shutil.copytree(archive / version, destination / version)
    if releases:
        shutil.copytree(archive / releases[0], destination / LATEST)
    shutil.copytree(dev, destination / DEV)
    # The sitemap of the newest release lists the canonical address of every page, under `latest/`.
    sitemap = destination / default_version(releases) / "sitemap.xml"
    if sitemap.is_file():
        shutil.copyfile(sitemap, destination / "sitemap.xml")

    manifest = versions_manifest(releases)
    default = default_version(releases)
    prefix = urlsplit(base).path
    (destination / "versions.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (destination / "versions.css").write_text(VERSIONS_CSS, encoding="utf-8")
    (destination / "versions.js").write_text(VERSIONS_JS, encoding="utf-8")
    (destination / "index.html").write_text(index_page(default), encoding="utf-8")
    not_found = not_found_page(site_name, prefix, known_segments(manifest), default)
    (destination / "404.html").write_text(not_found, encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    build_parser = commands.add_parser("build", help="build the docs of one version")
    build_parser.add_argument("version", help=f"`{DEV}` or a minor release such as `0.4`")
    build_parser.add_argument("destination", type=Path, help="folder to write, missing or empty")
    build_parser.add_argument("--ref", help="commit to build, such as `v0.4.0`, instead of the working tree")

    publish_parser = commands.add_parser("publish", help="build a release tag into the docs-site worktree")
    publish_parser.add_argument("tag", help="release tag such as `v0.4.1`, built as its minor's folder")

    assemble_parser = commands.add_parser("assemble", help="assemble the whole site")
    assemble_parser.add_argument("archive", type=Path, help="checkout of the docs-site branch")
    assemble_parser.add_argument("dev", type=Path, help=f"`{DEV}` build")
    assemble_parser.add_argument("destination", type=Path, help="folder to write, missing or empty")

    options = parser.parse_args()
    try:
        if options.command == "build":
            build(options.version, options.destination, options.ref)
        elif options.command == "publish":
            target = publish(options.tag)
            print(f"Built {options.tag} into {target}. Commit it on {ARCHIVE_BRANCH}, push, and deploy:")
            print(f"  git -C {target.parent} add {target.name}")
            print(f"  git -C {target.parent} commit -m 'docs: publish {target.name}'")
            print(f"  git -C {target.parent} push origin {ARCHIVE_BRANCH}")
            print("  gh workflow run docs.yml --ref master")
        else:
            manifest = assemble(options.archive, options.dev, options.destination)
            names = ", ".join(entry["version"] for entry in manifest)
            print(f"Assembled {names} into {options.destination}")
    except DocsVersionError as error:
        print(f"docs_versions.py: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"docs_versions.py: {' '.join(error.cmd)} failed", file=sys.stderr)
        if error.stderr:
            print(error.stderr, file=sys.stderr, end="")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
