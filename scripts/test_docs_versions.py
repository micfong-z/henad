"""Unit tests for `docs_versions.py`. Run with `python3 -m unittest discover -s scripts`."""

from __future__ import annotations

import datetime
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from docs_versions import (
    OVERRIDES,
    ROOT,
    VERSIONS_CSS,
    VERSIONS_JS,
    DocsVersionError,
    assemble,
    default_version,
    fallback_path,
    index_page,
    known_segments,
    localize_not_found,
    not_found_page,
    patch_config,
    read_config,
    release_folders,
    tag_minor,
    to_toml,
    versions_manifest,
)

RELEASES = ["0.4", "0.3"]
KNOWN = ["dev", "0.4", "latest", "0.3"]


class SortTests(unittest.TestCase):
    def test_release_folders_sort_numerically_newest_first(self):
        with tempfile.TemporaryDirectory() as scratch:
            archive = Path(scratch)
            for name in ["0.3", "0.10", "0.9", "1.0", "latest", "dev", ".git", "0.4.1", "01.2"]:
                (archive / name).mkdir()
            (archive / "0.8").write_text("a file, not a folder")
            self.assertEqual(release_folders(archive), ["1.0", "0.10", "0.9", "0.3"])

    def test_a_tag_maps_to_its_minor(self):
        self.assertEqual(tag_minor("v0.4.1"), "0.4")
        self.assertEqual(tag_minor("v1.10.0"), "1.10")

    def test_tags_other_than_releases_are_rejected(self):
        for tag in ["0.4.1", "v0.5.0-rc.1", "v0.4", "latest"]:
            with self.assertRaises(DocsVersionError):
                tag_minor(tag)


class ManifestTests(unittest.TestCase):
    def test_dev_comes_first_and_the_newest_release_is_latest(self):
        self.assertEqual(
            versions_manifest(RELEASES),
            [
                {"version": "dev", "title": "dev", "aliases": []},
                {"version": "0.4", "title": "0.4", "aliases": ["latest"]},
                {"version": "0.3", "title": "0.3", "aliases": []},
            ],
        )

    def test_without_a_release_the_site_holds_dev_alone(self):
        self.assertEqual(versions_manifest([]), [{"version": "dev", "title": "dev", "aliases": []}])
        self.assertEqual(default_version([]), "dev")
        self.assertEqual(default_version(RELEASES), "latest")

    def test_known_segments_hold_versions_and_aliases(self):
        self.assertEqual(known_segments(versions_manifest(RELEASES)), KNOWN)


class FallbackTests(unittest.TestCase):
    def test_a_path_from_before_the_versions_moves_under_latest(self):
        self.assertEqual(fallback_path("/henad/guide/app/", "/henad/", KNOWN, "latest"), "/henad/latest/guide/app/")
        self.assertEqual(fallback_path("/henad/license.html", "/henad/", KNOWN, "latest"), "/henad/latest/license.html")

    def test_a_missing_page_of_a_version_shows_the_page(self):
        for path in ["/henad/latest/missing/", "/henad/0.3/missing/", "/henad/dev/missing", "/henad/0.4/"]:
            self.assertIsNone(fallback_path(path, "/henad/", KNOWN, "latest"), path)

    def test_a_path_outside_the_site_shows_the_page(self):
        self.assertIsNone(fallback_path("/other/guide/", "/henad/", KNOWN, "latest"))

    def test_a_folder_named_like_a_version_is_matched_whole(self):
        self.assertEqual(fallback_path("/henad/0.30/", "/henad/", KNOWN, "latest"), "/henad/latest/0.30/")
        self.assertEqual(fallback_path("/henad/latest-x/", "/henad/", KNOWN, "latest"), "/henad/latest/latest-x/")

    def test_before_any_release_paths_move_under_dev(self):
        self.assertEqual(fallback_path("/henad/guide/", "/henad/", ["dev"], "dev"), "/henad/dev/guide/")


class PageTests(unittest.TestCase):
    def test_the_not_found_page_carries_the_prefix_and_the_versions(self):
        page = not_found_page("Henad", "/henad/", KNOWN, "latest")
        self.assertIn('var prefix = "/henad/", known = ["dev", "0.4", "latest", "0.3"], fallback = "latest";', page)
        self.assertIn('<a href="/henad/latest/">Go to the latest release.</a>', page)

    def test_a_version_404_page_points_at_its_own_folder(self):
        page = '<link href="/henad/latest/assets/main.css"><script>{"base":"/henad/latest"}</script>'
        page += '<a href="/henad/latest/../latest/">x</a><a href="/henad/latest-notes/">y</a>'
        self.assertEqual(
            localize_not_found(page, "https://example.org/henad/", "0.3"),
            '<link href="/henad/0.3/assets/main.css"><script>{"base":"/henad/0.3"}</script>'
            '<a href="/henad/0.3/../latest/">x</a><a href="/henad/latest-notes/">y</a>',
        )

    def test_the_index_redirects_to_latest(self):
        page = index_page("latest")
        self.assertIn('content="0; url=latest/"', page)
        self.assertIn('location.replace("latest/"', page)


class ConfigTests(unittest.TestCase):
    def test_the_patch_sets_the_version_and_leaves_the_original(self):
        document = {"project": {"site_name": "Henad", "site_url": "https://example.org/henad/", "theme": {}}}
        patched = patch_config(document, "0.3", "https://example.org/henad/", ".site-0.3")
        project = patched["project"]
        self.assertEqual(project["site_url"], "https://example.org/henad/latest/")
        self.assertEqual(project["site_dir"], ".site-0.3")
        self.assertEqual(project["extra"]["version"], {"provider": "mike", "default": "latest", "alias": True})
        self.assertEqual(project["extra"]["docs_version"], "0.3")
        self.assertEqual(project["extra"]["scope"], "/henad/")
        self.assertEqual(project["theme"]["custom_dir"], str(OVERRIDES))
        self.assertEqual(document["project"]["theme"], {})
        self.assertNotIn("extra", document["project"])

    def test_a_theme_given_by_name_becomes_a_table(self):
        patched = patch_config({"site_name": "Henad", "theme": "material"}, "dev", "https://example.org/", "site")
        self.assertEqual(patched["theme"], {"name": "material", "custom_dir": str(OVERRIDES)})

    def test_the_patched_repository_config_reads_back(self):
        document = read_config(ROOT)
        patched = patch_config(document, "dev", "https://example.org/henad/", ".site-dev")
        self.assertEqual(tomllib.loads(to_toml(patched)), patched)

    def test_awkward_strings_read_back(self):
        document = {"project": {"name": 'quote " backslash \\ tab \t delete \x7f emoji \U0001f600', "list": [1, 2.5]}}
        self.assertEqual(tomllib.loads(to_toml(document)), document)

    def test_a_date_has_no_form(self):
        with self.assertRaises(TypeError):
            to_toml({"project": {"date": datetime.date(2026, 11, 28)}})


class AssembleTests(unittest.TestCase):
    def test_the_site_holds_every_version_and_the_root_files(self):
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            archive, dev, site = scratch / "archive", scratch / "dev", scratch / "site"
            for version in ["0.3", "0.4"]:
                (archive / version).mkdir(parents=True)
                (archive / version / "index.html").write_text(version)
                (archive / version / "sitemap.xml").write_text(f"sitemap {version}")
            (archive / "README.md").write_text("branch")
            dev.mkdir()
            (dev / "index.html").write_text("dev")

            manifest = assemble(archive, dev, site)

            self.assertEqual([entry["version"] for entry in manifest], ["dev", "0.4", "0.3"])
            self.assertEqual(
                sorted(path.name for path in site.iterdir()),
                [
                    *["0.3", "0.4", "404.html", "dev", "index.html", "latest"],
                    *["sitemap.xml", "versions.css", "versions.js", "versions.json"],
                ],
            )
            self.assertEqual((site / "latest" / "index.html").read_text(), "0.4")
            self.assertEqual((site / "sitemap.xml").read_text(), "sitemap 0.4")
            self.assertEqual((site / "dev" / "index.html").read_text(), "dev")
            self.assertEqual(json.loads((site / "versions.json").read_text()), manifest)

    def test_the_banner_stylesheet_is_written_at_the_root(self):
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / "archive").mkdir()
            (scratch / "dev").mkdir()
            assemble(scratch / "archive", scratch / "dev", scratch / "site")
            stylesheet = (scratch / "site" / "versions.css").read_text()
            self.assertEqual(stylesheet, VERSIONS_CSS)
            for variable in ["--mcs-gray-100", "--mcs-gray-900", "--mcs-orange-700", "--mcs-orange-500"]:
                self.assertIn(f"var({variable})", stylesheet)
            self.assertIn('[data-md-color-scheme="slate"] [data-md-component="outdated"] .md-banner {', stylesheet)

    def test_the_selector_script_is_written_at_the_root(self):
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / "archive").mkdir()
            (scratch / "dev").mkdir()
            assemble(scratch / "archive", scratch / "dev", scratch / "site")
            script = (scratch / "site" / "versions.js").read_text()
            self.assertEqual(script, VERSIONS_JS)
            self.assertIn('setAttribute("data-version-select", "click")', script)
            self.assertIn('closest(".md-version__current")', script)
            self.assertIn('"aria-expanded"', script)

    def test_the_stylesheet_opens_the_list_on_the_open_class_alone(self):
        closed = '[data-version-select="click"] .md-version:is(:hover, :focus-within) .md-version__list'
        opened = '[data-version-select="click"] .md-version.md-version--open .md-version__list'
        self.assertIn(closed, VERSIONS_CSS)
        self.assertIn(opened, VERSIONS_CSS)
        # Without the script nothing sets the attribute, and the theme's hover and focus rules apply.
        self.assertNotIn("\n.md-version", VERSIONS_CSS)

    def test_the_override_loads_the_root_stylesheet_and_script(self):
        override = (OVERRIDES / "main.html").read_text()
        self.assertIn('<link rel="stylesheet" href="{{ base_url }}/../versions.css">', override)
        self.assertIn('<script src="{{ base_url }}/../versions.js" defer></script>', override)

    def test_a_taken_destination_is_rejected(self):
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / "archive").mkdir()
            (scratch / "dev").mkdir()
            (scratch / "site").mkdir()
            (scratch / "site" / "file").write_text("taken")
            with self.assertRaises(DocsVersionError):
                assemble(scratch / "archive", scratch / "dev", scratch / "site")


if __name__ == "__main__":
    unittest.main()
