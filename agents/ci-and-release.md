# CI and releases

What CI runs beyond `./check.sh`, the release procedure, the licence page and the toolchain pins.

## CI jobs

`./check.sh` runs every line of the command block in `AGENTS.md` but the install, and skips
`cargo deny` where cargo-deny is not installed. CI alone runs `cargo package --workspace --exclude
henad-tutorial --no-verify --locked` (the `package` job, on manifest changes), `cargo +1.95 check
--workspace --locked` and the facade with every feature on 1.95 (`msrv`), `cargo check -p henad`
with no features and then with each feature alone (`features`), clippy on the pinned nightly for
wasm32 with `RUSTFLAGS="-C target-feature=+atomics,+bulk-memory"` and a `CARGO_TARGET_DIR` of its
own, over `-p henad-app` and over `-p henad --features app,example-models` (`lint`), `actionlint`
over `templates/model-project/.github/workflows/*.yml` (`lint`), and every published crate's docs
as docs.rs builds them, through `scripts/docs_rs.py` from each crate's `[package.metadata.docs.rs]`
table on the pinned nightly (`docs`). The `test` job runs on Ubuntu, macOS and Windows under
`HENAD_REQUIRE_GPU=1`, and prints the adapter with `cargo run -p henad-cli -- --info` first. The
`web` job builds with `build_web.sh build --release`, then checks that `dist/henad-app.js` holds
`wbg_rayon_start_worker` and `initThreadPool` and that `dist/snippets/` holds wasm-bindgen-rayon's
`workerHelpers.no-bundler.js`. The `ports` job checks the reference ports outside the workspace:
`cargo check --all-targets` over `benchmarks/krabmaga`, with and without its `parallel` feature,
the Mesa models imported through `uv run --project benchmarks/mesa`, and two Game of Life steps on
a 16 by 16 grid through `benchmarks/mesa/bench.py` and `benchmarks/agents_jl/bench.jl` (Julia
1.12). To run a `ports` or `web` step by hand, run its script from `ci.yml` at the repository root.
CI runs in two tiers. The `scope` job decides which jobs run, and `scripts/ci_tiers.py` holds both
tiers, with its own tests in `scripts/test_ci_tiers.py`. A push to any branch, and a pull request
from a fork, run the quick tier. A pull request from a branch of this repository runs nothing, since
its push already ran. The quick tier diffs the push against its previous commit (a new branch
against `master`) and passes the changed paths to `ci_tiers.py scope`. A base it cannot fetch, such
as one a force-push dropped, turns on every quick job. A change that only the docs site reads
(`docs/` but `docs/guide/first-model/`, `agents/`, `AGENTS.md`, `README.md`, `zensical.toml`, the
docs workflow) runs no workspace job, a change under `benchmarks/` runs `ports`, and a manifest or
lock change runs `package`. Every other change runs `lint`, `test`, `web`, `features` and `msrv`.
The quick `test` runs `ci_tiers.py test quick`: every target but the benchmarks, with `--exact` and
a `--skip` for each line of `scripts/slow_tests.txt`, and the doc tests and the facade doc test on
Linux alone. `ci_tiers.py check` then fails when a line of the list names no test, or a test in more
than one crate, since a `--skip` applies to every test binary. The nightly schedule (03:17 UTC,
`master` alone, nothing when no commit landed since the last successful nightly run) and
`workflow_dispatch` run the full tier: every job, `docs` and `downstream` included, and `cargo test
--all-targets` with every doc test on the three platforms. A test that takes 20 seconds or more on
the Windows runner goes into the slow list, while the tests that guard a Windows-only fault (the
text comparisons of embedded files, the probe tests, `gpu_cases`) stay in the quick tier.
`./check.sh` runs the full tier's tests, and `./check.sh --quick` the quick tier's. The `downstream`
job runs with `CARGO_TERM_COLOR=never`, and the release checklist dispatches it. It runs the
verified packaging in two fresh target directories, the second with the facade's features, and
deletes both builds, copies the template outside the checkout, pins `henad` and `henad-build` to
`=<version>` (three lines), patches every crate it uses to the unpacked tarballs under the verify
directory's `package/`, and generates a lock.
Then, in order: both `henad` and `henad-build` resolve with a null `source`, henad-models is
absent, strict clippy (`-D unreachable_pub -D unused_qualifications`), `scripts/ci.sh test` under
`HENAD_REQUIRE_GPU=1`, a second `cargo build -v` with nothing `Dirty`, `Compiling` or `Running`, a
stable wasm32 check of the library with `--no-default-features` and `RUSTFLAGS=""`, `ci.sh
lint-web`, `build_web.sh` refusing `RUSTFLAGS`, `ci.sh web`, a comment appended to `src/vote.rs`
recompiling no henad crate, an unreferenced shader added under `src/probe/` compiling under
`-D warnings`, the CLI's dry run of `specs/vote.toml`, and the CPU-only crate (`gpu_vote`, its
lines and the `ShaderBuild` line removed) sweeping and resuming with no `build_changed` warning.
The wasm32 steps run before any step changes the copy. To run it by hand, run each step's script
from `ci.yml` with `RUNNER_TEMP` set to a directory outside any git work tree and
`CARGO_TERM_COLOR=never`, and pass `--allow-dirty` to `cargo package` on an uncommitted tree.

The docs workflow, `docs.yml`, builds the site's `dev/` folder with `python3
scripts/docs_versions.py build dev`, which runs `uv run --locked zensical build` on a patched copy
of `zensical.toml`. A pull request stops there. A push to `master` and a dispatch then fetch the
`docs-site` branch when `git ls-remote` finds it, assemble the site with `docs_versions.py assemble`
and upload it, and the deploy job runs on `master` alone, the one branch the `github-pages`
environment accepts. A push to `docs-site` runs nothing, since the branch holds no workflow file.
`agents/docs-site.md` describes the versioned site.

## Releases

Preview a release's notes: `python3 scripts/changelog_section.py 0.1.0` (what the tag build puts in
the release body; it refuses a section with no date)
Cut a release: `docs/developing/releasing.md` holds the order (bump the version, every requirement
and the template's three, and on a breaking release the facade README's line, the guide's
admonitions and its typed dependency snippets, regenerate `docs/license.html`, `cargo update
--workspace`, date the CHANGELOG, commit and push, run the checklist on that commit, tag, publish
the crates, then publish the docs with `python3 scripts/docs_versions.py publish v0.x.y`, commit on
`docs-site`, push it and run `gh workflow run docs.yml --ref master`), the checklist the maintainer
copies into an issue per release (both verified packaging passes in a fresh `CARGO_TARGET_DIR`, the
second with the facade's features, `gh workflow run ci.yml --ref <branch>` for the `downstream`,
`msrv`, `features` and `docs` jobs, a native check on the pinned nightly, `cargo semver-checks`, a
WGSL diff and a review of the hidden items another crate calls on a patch release, `cargo publish
--workspace --dry-run --locked` in a fresh `CARGO_TARGET_DIR`), the paced publish and the stability
policy. The maintainer runs every publish by hand. Never tag, publish or bump the version unasked.

## Third-party licence page

Regenerate the third-party licence page: `cargo about generate about.hbs -o docs/license.html`
(needs `cargo-about`, pinned to 0.9.1 in CI; the `lint` job fails when the committed page and the
dependency tree disagree). A crate shipping two files under one licence gets a `clarify` entry in
`about.toml`, as `rfd` and `miniz_oxide` have. Left alone, cargo-about keeps whichever file its
directory walk finds first, and walk order depends on the filesystem. A page generated on macOS can
then fail the check on Linux, or pass it by luck, as `miniz_oxide` did. The app's five fonts are no
crates, and their section of the page is static HTML in `about.hbs`. Their sources, licences and the
procedure that rebuilds Henad Sans and Henad Mono from IBM Plex are in
`crates/henad-app/assets/fonts/SOURCES.md`.

## Toolchain

Toolchain is pinned via `rust-toolchain` (1.97, with rustfmt/clippy/wasm32-unknown-unknown target).
The web build is the exception and runs on one dated nightly, named in
`templates/model-project/scripts/web-toolchain` and selected by `scripts/build_web.sh`, which prints
the install line in `AGENTS.md` when the toolchain or its `rust-src` is missing. The Trunk release
sits beside it in `templates/model-project/scripts/trunk-version`. CI, vercel.json and the docs read
both files, and the repository holds one pin. `trunk-sha256` beside them holds the SHA-256 of that
release's Linux x86_64 tarball, which Henad's CI and the template's both check before extracting it,
so a Trunk bump changes both files. Threads on wasm need
`-C target-feature=+atomics,+bulk-memory,+mutable-globals` and a std rebuilt to match, so the
nightly needs `rust-src`. That script is the only supported way to build for the web; a bare
`trunk build` produces a binary whose thread pool cannot start. It also unsets
`CARGO_ENCODED_RUSTFLAGS`, which would otherwise outrank the `RUSTFLAGS` it sets.

The root `index.html` holds a loading bar inside `loading_text`, the element henad-app's `start_web`
removes once the app has started and writes a start failure into. `assets/loader.mjs`, which Trunk
loads through `data-initializer`, fills the bar with the share of the wasm module downloaded, pulses
it full with Starting until the app has started, and replaces it with the error of a failed load.
Its total is the size of the shipped wasm file. Trunk measures the file before wasm-opt, and
`scripts/web_wasm_size.sh`, a `post_build` hook in `Trunk.toml`, writes the shipped size into the
page's `__trunkInitializer(init, '<wasm>', <size>, ...)` call. A Trunk bump has to keep that call's
form. The hook fails the build when the page holds no such call or several, and the `web` job runs
it. The template's page has no bar.
