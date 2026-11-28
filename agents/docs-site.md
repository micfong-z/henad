# Documentation site

`docs/` is the published documentation site, built by [Zensical](https://zensical.org) from
`zensical.toml` at the repository root. Zensical reads MkDocs Material's configuration format and
Material's Markdown dialect, so admonitions are `!!! note`, not GitHub's `> [!NOTE]`, which renders
as a literal blockquote. Python dependencies are pinned in `pyproject.toml` and `uv.lock`.

The published site keeps one folder per minor release from 0.3 on, built at the release's newest
tag, beside `dev/`, built from `master`, and `latest/`, a copy of the newest release.
`scripts/docs_versions.py` builds and assembles it, and the `docs-site` branch holds the release
folders and a README alone. The docs workflow builds `dev/` on every pull request, and on a push to
`master` or a dispatch it also adds the folders of `docs-site` and deploys the site to GitHub Pages
through Actions. Only `master` deploys, the one branch the `github-pages` environment accepts. A
push to `docs-site` runs no workflow, since the branch holds no workflow file, and a release
dispatches the docs workflow on `master` after it. `docs/developing/releasing.md` holds the steps
and the layout.

A versioned build runs on a patched copy of `zensical.toml`, written beside it and removed after the
build: `site_url` ends in `latest/`, so every canonical link points at the newest release,
`extra.version` turns on the theme's version selector, `extra.docs_version` names the version, and
`theme.custom_dir` points at `scripts/docs-overrides`. A tag builds in a temporary worktree with its
own `uv.lock`. The override comes from the checkout running the script, and has to work with the
Zensical of every published tag (0.0.56 for 0.3 and 0.4). It fills in the banner that the theme
shows on every version but the newest release, linking to the same page under `latest/`, and
replaces the theme's banner script. That script passes a relative `base_url` to `new URL` without a
base, and throws on every page. A plain `uv run zensical build` or `serve` has no selector and no
banner.

The site's look is CSS over Zensical's modern variant, with no template override and no script apart
from that override. `docs/stylesheets/mcs.css` lists the MCS entries as `--mcs-<hue>-<step>`, equal
to `ui/mcs.rs`, and `docs/stylesheets/henad.css` names them by role per scheme (`--hd-*`) and points
Zensical's `--md-*` variables at the roles. A new style takes a role rather than a hex value, and
corners are square everywhere. Code is set in subsets of Iosevka Micfong under `docs/assets/fonts`,
and `theme.font = false` keeps Google Fonts out. A fence in a new language needs a label line in
`henad.css`.

Anything under `docs/` is published, the session records included. Those sit under
`developing/agent-record/` behind a landing page that tells readers what they are. Notes written for
nobody but the maintainer still do not belong anywhere under `docs/`.

Code examples are included from real workspace files rather than retyped, so an example cannot
drift from the code it documents. The include reads

```md
--8<-- "crates/henad-models/src/game_of_life.rs:step_cell"
```

and the named region is marked in the source with a pair of comments:

```rust
// --8<-- [start:step_cell]
// --8<-- [end:step_cell]
```

Those two lines are a build directive rather than a comment, and are the one exception to the
comment rules in `AGENTS.md`. Do not include by line range, which is also supported and drifts
silently. A whole-file include strips the markers, so a page can show a file whole and in parts.

The template's regions take each file's comment form, `# --8<-- [start:profile]` in TOML and
shell and `<!-- --8<-- [start:fetch] -->` in HTML and Markdown, so a user's copy stays readable.
Its Rust files carry no markers and are included whole. `crates/henad/examples/complete.rs` carries
regions for `guide/library.md`, and its README copy leaves the marker lines out.
`crates/henad/tests/facade_paths.rs` carries the page's two other regions. Every page that
includes template or tutorial code opens with an `!!! info "Henad 0.x"` admonition naming the
release it describes, since `dev/` deploys from `master` and can run ahead of crates.io. An
unused region is deleted with its include.
