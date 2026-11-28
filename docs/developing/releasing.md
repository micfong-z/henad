---
title: Releasing
description: How a version is cut and published to crates.io, the checklist each release runs, and what a release may change.
icon: material/tag-outline
---

# Releasing

A release is a git tag on `master` and nine crates on crates.io.
Pushing `vX.Y.Z` drafts a GitHub release whose body is that version's `CHANGELOG.md` section, and the maintainer publishes the crates by hand.
Nothing is published without a human running the command or pressing the button.

## Versions

Nine crates publish: henad-core, henad-build, henad-compute, henad-models, henad-graph, henad-explore, henad-cli, henad-app and henad.
All nine share the version in `[workspace.package]`, and every release moves them together.
Each requires its siblings at that version with a caret, as in `henad-core = "0.4.0"`, and `scripts/check_packaging.sh` checks that every requirement equals the workspace version.
A crate then never resolves against a sibling older than itself.

A downstream crate requires `henad` and `henad-build` at the release's major and minor, as in `"0.4"`, and picks up a patch release with `cargo update -p henad`.
The tutorial crate, `examples/tutorial`, sets `publish = false` and never publishes.

## The release checklist

Copy the checklist into an issue titled "Release 0.x.y" once the release branch is pushed, and tick it off on the branch's commit, the commit to be tagged.

```markdown
- [ ] `[workspace.package]` carries the release's version, and so does every `henad-*` entry of `[workspace.dependencies]`.
- [ ] The root `pyproject.toml` and `uv.lock` carry the release's version.
- [ ] `templates/model-project/Cargo.toml` requires the release's major and minor in all three places: `henad` and `henad-build`, and the `henad` line of `[dev-dependencies]`.
- [ ] `docs/license.html` is regenerated, and the `lint` job passes on it.
- [ ] The CHANGELOG section of the release is dated, and `python3 scripts/changelog_section.py 0.x.y` prints the notes.
- [ ] The `fetch` region of `templates/model-project/README.md` names the tag about to be made.
- [ ] Every line that the `git grep` of step 1 lists names the release's version or its major and minor, apart from parameter values, versions of other crates and lines about earlier releases.
- [ ] `templates/model-project/Cargo.lock` does not exist.
- [ ] Verified packaging, default features, in a fresh target directory:
      `CARGO_TARGET_DIR="$(mktemp -d)" cargo package --workspace --exclude henad-tutorial --locked`
- [ ] Verified packaging of the facade's features, in a fresh target directory of its own:
      `CARGO_TARGET_DIR="$(mktemp -d)" cargo package --workspace --exclude henad-tutorial --locked --features henad/example-models,henad/app,henad/cli,henad/testing,henad/model-files`
- [ ] A dispatched run of CI's full tier passes on this commit, with every test on the three platforms and the `downstream` and `docs` jobs that no push runs:
      `gh workflow run ci.yml --ref release-0.x.y`
- [ ] A native check on the pinned nightly prints no future-incompatibility warning for a Henad crate, since docs.rs builds on nightly, and CI runs that nightly only to lint and build for wasm32 and to build each crate's documentation through `scripts/docs_rs.py`:
      `CARGO_TARGET_DIR="$(mktemp -d)" cargo +"$(cat templates/model-project/scripts/web-toolchain)" check --workspace --all-targets --all-features`
- [ ] The facade's rendered `henad::params` page is its own module, listing `ValueError` and `format_value`, and not henad-core's `params` module with `ParamStore`:
      `cargo doc --locked -p henad --no-deps --all-features && grep -c 'ValueError' target/doc/henad/params/index.html`
- [ ] Patch release only: `cargo semver-checks` over the published crates against the previous release.
- [ ] Patch release only: `git diff v0.x.(y-1) -- 'crates/henad-core/src/**/*.wgsl'` changes no import path, item name, signature, struct layout or `WORKGROUP`.
- [ ] Patch release only: `git diff v0.x.(y-1) -- crates` changes no `#[doc(hidden)]` item that another Henad crate uses.
      `git grep -n 'doc(hidden)' -- crates` lists the hidden items.
- [ ] `CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --workspace --dry-run --locked`
- [ ] `master` fast-forwards to this commit: `git fetch origin && git merge-base --is-ancestor origin/master HEAD`
- [ ] Once the crates are published, the release's docs are on `docs-site`, and the version selector of https://micfong-z.github.io/henad/latest/ shows the release's major and minor.
```

The two packaging passes build every crate from its tarball, against the other crates' tarballs, before anything is uploaded.
`cargo package` verifies default features alone, and the facade has no default features, so the second pass builds its gated items.
Each pass uses a fresh `CARGO_TARGET_DIR`, and so do the publish dry run and every publish.
Cargo extracts its overlay of unpublished crates under `~/.cargo/registry/src/`, at a path set by the target directory, and keeps an earlier run's extraction of the same version.
A verify in the usual target directory can then build the new crates against an old henad-core.

The `downstream` job copies the template outside the checkout, points it at the packaged crates, and runs what a user of the template runs: the strict lint, the tests with a GPU required, the web build and its checks, a rebuild after a model edit, and a sweep with a resume.
CI's full tier runs it, nightly on `master` and on a dispatch, and the checklist dispatches it on the release branch.
The full tier also runs the `docs` job, and no push runs either job.
A push runs `msrv` and `features` with the rest of the quick tier, unless it changes only paths under `benchmarks/` or paths that only the docs site reads.
To run the `downstream` job's steps by hand, run each step's script from `.github/workflows/ci.yml` with `RUNNER_TEMP` set to a directory outside any git work tree and `CARGO_TERM_COLOR=never`, as the job does.
Two of its steps grep cargo's log, and a colour code splits the words they match.

`cargo semver-checks` cannot see WGSL.
The shared modules under `crates/henad-core/src/` form a separate interface, and the diff review applies the [stability](#stability) rules to them.
`cargo semver-checks` does not see `#[doc(hidden)]` items either, and the hidden items that one Henad crate calls in another form a contract of the same kind.

## Cutting a release

A release is prepared on a branch of its own, and `master` moves only once the release is ready.
The web app and the development docs deploy from `master`, and the template's `fetch` command downloads a tag that has to exist when the site deploys.

1. **Bump the version on a release branch.**
   `git switch -c release-0.4.0` starts the branch from `master`.
   Set `[workspace.package] version`, every `henad-*` entry of `[workspace.dependencies]`, and the template's three requirements in `templates/model-project/Cargo.toml`: `henad` and `henad-build`, and `henad` under `[dev-dependencies]`.
   Set the tag in the `fetch` region of `templates/model-project/README.md` as well, and the version in the commands and examples of this page.
   A breaking release also sets its major and minor in the `// Cargo.toml:` line that opens both the program in `crates/henad/README.md` and `crates/henad/examples/complete.rs`, in the `!!! info "Henad 0.x"` admonitions, in the dependency snippets typed into `docs/guide/library.md`, `docs/authoring/testing.md` and `docs/reference/cli.md`, and in the `engine_version` of the `--json` sample in `docs/reference/cli.md`.
   `git grep -nE 'Henad 0\.[0-9]+|"0\.[0-9]+(\.[0-9]+)?"|(^|[^0-9.])v?0\.[0-9]+\.[0-9]+' -- 'docs/*.md' crates/henad/README.md crates/henad/examples agents templates/model-project/README.md ':!docs/developing/agent-record'` lists the lines to check, along with parameter values such as `"0.05"`, versions of other crates and lines about earlier releases.
   `scripts/check_packaging.sh` checks that the workspace requirements match the version, and that the template's three requirements and the README's dependency line match its major and minor.
   Set `version` in the root `pyproject.toml`, the documentation site's project, and run `uv lock`.

2. **Refresh `Cargo.lock`**, which records the workspace's own versions.

    ```bash
    cargo update --workspace
    cargo deny --locked check advisories
    ```

    `cargo deny` rejects a yanked version in the lock, and each error names the `cargo update -p` that replaces it.
    The `lint` job runs the same check.

3. **Regenerate the licence page** from the refreshed lock.
   The page lists every crate with its version, and the `lint` job fails on a stale page.

    ```bash
    cargo about generate about.hbs -o docs/license.html
    ```

4. **Date the version in `CHANGELOG.md`.**
   The release's notes sit under its own heading below an empty `## [Unreleased]`, and that heading takes the date, `## [0.4.0]` becoming `## [0.4.0] - 2026-11-25`.
   Notes still under `## [Unreleased]` move below the release's heading first.
   A release without a heading yet opens one right below `## [Unreleased]`.
   Repoint the link definitions at the foot of the file.

5. **Read the notes before anyone else does.**

    ```bash
    python3 scripts/changelog_section.py 0.4.0
    ```

    This prints exactly what the release body will be.

6. **Commit the bump and push the branch.**
   The push runs CI's quick tier.

    ```bash
    git push -u origin release-0.4.0
    ```

7. **Open the checklist issue and run the [checklist](#the-release-checklist) on that commit.**
   Its dispatch runs CI's full tier on the branch.
   CI does not run on tags, so a draft release does not show that the tree builds.

8. **Fast-forward `master` to the branch, tag the same commit, and push both.**

    ```bash
    git switch master
    git merge --ff-only release-0.4.0
    git tag v0.4.0
    git push origin master v0.4.0
    ```

    The push deploys the web app and the development docs, and drafts the release.
    The development docs name a version that crates.io lacks until the next step publishes the crates.

9. **Publish the crates**, as [below](#publishing-to-cratesio).

10. **Publish the docs of the release**, as [below](#the-documentation-site).

    ```bash
    python3 scripts/docs_versions.py publish v0.4.0
    git -C ../henad-docs-site add 0.4
    git -C ../henad-docs-site commit -m "docs: publish 0.4"
    git -C ../henad-docs-site push origin docs-site
    gh workflow run docs.yml --ref master
    ```

    `publish` builds the tag into the `0.4/` folder of the worktree that has `docs-site` checked out, here `../henad-docs-site`, and replaces the folder of an earlier patch release.
    `git worktree add ../henad-docs-site docs-site` adds that worktree once.
    A push to `docs-site` runs no workflow, since the branch holds no workflow file.
    The dispatch runs the docs workflow on `master`, which deploys the site with the new folder as `latest/`.

11. **Read the draft and publish it.**

12. **Check the deployed web app.**
    Its About window shows the released version once `master` has deployed.

## Publishing to crates.io

The crates publish in dependency order.
crates.io allows five new crates in a burst and then one every ten minutes, and nine new crates publish in five rounds:

```bash
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --workspace --dry-run --locked
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --locked -p henad-core -p henad-build -p henad-compute -p henad-models -p henad-graph
# ten minutes later
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --locked -p henad-explore
# ten minutes later
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --locked -p henad-cli
# ten minutes later
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --locked -p henad-app
# ten minutes later
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --locked -p henad
```

Each command verifies in a fresh target directory, as the packaging passes do.
henad-models comes before the two hosts, whose optional dependency on it has to resolve, and henad-graph before henad-explore and henad-app, which depend on it.
A rate limit hit part way leaves the earlier crates published, and the run resumes with `-p` for the remaining crates.
`cargo publish --workspace` skips the tutorial crate.

A release whose crates all exist adds versions, and crates.io allows thirty new versions in a burst:

```bash
CARGO_TARGET_DIR="$(mktemp -d)" cargo publish --workspace --locked
```

The first release with henad-graph publishes the same way, since its one new crate fits in the burst of five.
Its token carries both `publish-new` and `publish-update`.
A token scoped to `publish-update` alone publishes the crates ahead of henad-graph and stops the run there.
The run then resumes with `-p` for the remaining crates once a token with both scopes is in place.

Cargo 1.97 or later is required.
Cargo 1.96 raised a false deadlock error while waiting for the registry.

A broken release is yanked, and a patch release of all nine follows.

### The crates.io account

- crates.io requires a verified email before any publish, and the maintainer's account has one.
- A release that creates a crate publishes with a token scoped to `publish-new`, as the first release did.
  The first release with henad-graph creates that crate, and its token takes `publish-update` as well for the other eight.
  Every other release publishes with a token scoped to `publish-update`.
  Each token is limited to the `henad*` crates and carries an expiry.
- The maintainer is the sole owner of every crate.

The tag workflow never uploads.
Trusted publishing from a tag, through `rust-lang/crates-io-auth-action`, stays an option should the step ever be automated.

## What the tag build rejects

Four ways it stops rather than announcing something wrong:

- **The tag and the manifest disagree.**
  `v0.4.0` against a workspace still at `0.3.0` fails before anything is created.
- **The changelog has no section for the version.**
  The error lists the versions that the file does have.
- **The section carries no date.**
  `## [0.4.0]` with no date is a section still being written.
  `## [Unreleased]` fails at the previous check, since the file then has no section for the version.
- **The section is empty.**
  A dated heading with nothing under it but blank lines and link definitions fails, and no release is drafted.

A tag with a pre-release suffix, `v0.4.0-rc.1`, is marked as a pre-release on GitHub.
A candidate tag needs the workspace, every requirement and a dated section at the candidate's version.
A candidate tag drafts a GitHub release of its own, as a release tag does.

## What it does not do

No binaries are built or attached.
Users install the app and the command line from crates.io, at the opt-level every Henad number is measured at:

```bash
cargo install --locked --config profile.release.opt-level=2 henad-app henad-cli
```

`cargo install` builds a package as the root, and a package carries no profiles.
Without the `--config` it would build at Cargo's default of 3.

The web app deploys from `master`, never from a tag.
It is a Vercel project whose production deploys from `master`, with the install and build commands in `vercel.json`: the dated nightly and Trunk at the releases pinned in `templates/model-project/scripts/`, then `./scripts/build_web.sh build --release`.

## The documentation site

The site keeps the docs of each minor release from 0.3 on:

```text
micfong-z.github.io/henad/
├── versions.json   dev, then the releases newest first, the newest with the alias latest
├── versions.css    the style of the banner on an older version, loaded by every version
├── versions.js     opens the version selector on a click, loaded by every version
├── sitemap.xml     the sitemap of the newest release
├── index.html      redirects to latest/
├── 404.html        sends a path that names no version to the same path under latest/
├── latest/         a copy of the newest release
├── dev/            built from master
├── 0.4/            built at the newest v0.4 tag
└── 0.3/            built at v0.3.0
```

The `docs-site` branch holds the release folders and a README, and changes only at a release.
`scripts/docs_versions.py publish` builds a tag into its folder, with the tag's own `uv.lock` and the code its pages include.
The docs workflow runs on every push to `master` that changes a file other than the root `README.md`, and on a dispatch.
It builds `dev/` from `master`, adds the folders of `docs-site` and the root files, and deploys the site through GitHub Actions.
A pull request builds `dev/` alone.
Only a run on `master` deploys, since the `github-pages` environment accepts deploys from `master` alone.

Every version's pages carry a canonical link to the same page under `latest/`, and every version but the newest release shows a banner linking there.
The banner's text is built into each version, and its style comes from `versions.css`, so a restyle reaches every version at the next deploy.
The version selector opens on a click through `versions.js`, which reaches every version the same way.
A link from before the versions, such as `/henad/guide/app/`, reaches the same page under `latest/` through `404.html`.
The development docs include their code from the template, the tutorial crate and the facade's example, and between releases they can show calls that the published crates lack.
Every page that includes template or tutorial code states the Henad version it describes.

To check the site before a push, build `dev/` and assemble it with the folders of a `docs-site` worktree:

```bash
python3 scripts/docs_versions.py build dev /tmp/henad-docs/dev
python3 scripts/docs_versions.py assemble ../henad-docs-site /tmp/henad-docs/dev /tmp/henad-docs/site/henad
python3 -m http.server -d /tmp/henad-docs/site
```

The site then opens at http://localhost:8000/henad/.
`http.server` answers a missing page with its own error page, where GitHub Pages serves `404.html`.

## Stability

A **breaking release** goes from 0.x to 0.(x+1), and an item can break only in a breaking release.
A **patch release** goes from 0.x.y to 0.x.(y+1) and stays compatible, as Cargo's rule for 0.x versions requires.

- Every breaking release may break the API.
  Keep a Changelog 1.1, the format CHANGELOG.md follows, has no "Breaking" heading.
  Each break goes under Changed or Removed with a leading "Breaking:", and a "Migrating to 0.x" section that closes the release's notes says what a user changes for each break.
- A replacement that can sit beside the item it replaces ships at least one breaking release before that item is removed, with `#[deprecated(since, note)]` in between.
  A change that cannot keep the old form, such as a public field made private or given another type, breaks in one release, with its "Breaking:" line and migration note.
  So does the removal of an item that no public function takes or returns.
- Items under `#[doc(hidden)]` sit outside the documented surface, and serve only Henad's own crates.
  Among them are `__shader_support`, `__macro_support`, the `build_info!` constructor, `__COMPUTE_BUILD`, henad-core's `__VERSION`, the `__indices!` and `__buffer_flags!` macros, henad-build's `stamp_engine_commit` and `stamp_source_hash`, `ModelEntry::wrap_factory` with its `Factory` trait, `ModelEntry::__with_code`, and `AppOptions::__official`.
  henad-compute calls the graph maintenance methods of henad-core's `Network` (`spawn`, `retire`, `set_directed`, `should_repack`, `repack` and `rebuild`) and the two hidden methods of `ModelSource`, `__from_type_path` and `__with_build`.
  Under caret requirements, Henad's crates can resolve to different patch releases in one build.
  Within one 0.x no crate therefore removes or changes a hidden item that another Henad crate of that 0.x uses, a `HENAD_BUILD_*` variable name, or the shape of henad-build's generated code.
  `wrap_factory`, `Factory` and `__with_code` stay fully exempt, since only Henad's tests call them.
- The shared WGSL has its own interface.
  A change to a shared module's import path, item names, function signatures, struct layouts or `WORKGROUP`, or to a hand-written Rust mirror of a shared module, ships only in a breaking release.
  A fix to a function body can ship in a patch release, and changes `SHARED_WGSL_FNV1A64` with it.
- The major versions of the re-exported `wgpu` and `bytemuck` are part of Henad's API, and a new major version of either crate is a breaking release.
  So are the majors of the crates whose types appear in a public signature: `toml` and `serde_json` in `SpecFileError`, `SpecFile::from_json`, `SpecFile::to_toml`, `OutputError::Manifest`, `schema_json` and the `Value` fields of `Manifest` and `ManifestModel`, `toml` in henad-graph's `ModelHeader::read` and `EditorRegion`, `rayon` in `ExecutionError::Pool`, `ProbeError::Pool`, `SweepRunOptions::build_pool` and the runners' `new_in` and `spawn_in`, `log` in `init_web_logger`, and, for henad-app on wasm32, `wasm-bindgen-rayon`.
- Types whose fields authors fill by struct literal gain fields in a breaking release only: `BufferSpec`, `PassSpec`, `BindingDecl`, `SpringParams`, `Extent`, `LaneSpec`, `GpuGridAction`, `GpuAgentAction`, `ReduceSpec`, `DisplaySpec` and `WgslFile`.
  The enums that authors pick or match on, henad-core's `Domain`, `Boundary`, `NeighborhoodKind`, `PassId` and `TimeUnit`, gain variants in a breaking release only.
- `ParamDescriptor`, `StatDescriptor`, `StatEntry` and `ActionDescriptor` keep their fields private, and each holds its strings borrowed for `'static` or owned.
  Model code builds the descriptors through helpers and `const fn new`, and a model read at run time through `ParamDescriptor::new`, `StatDescriptor::owned` and `ActionDescriptor::owned`.
  `LaneSpec` inside `Structure` stays `&'static`, and `Structure::GpuGrid` and `Structure::GpuAgents` hold `Cow`s, with `GpuBufferInfo` and `GpuPassInfo` as the descriptions a compiled model and a model composed at run time both fill.
  The spec types (`SweepSpec`, `BlockSpec`, `RunSettings`, `MeasureSettings`, `SeedSettings`, `ActionSpec`, `FactorSpec` and the rest) stay exhaustive, since hosts and tests build them by literal.
- henad-models' items belong to the example models, and may change in any breaking release.
- `ParamValue` converts from `f32`, `u32` and `bool` alone.
  Another `From` impl would break the unsuffixed literals callers pass.
- A struct with public fields gains a field, and an enum gains a variant, in a breaking release only.
  That covers the enums that the engine produces and hosts match on, such as `ProgressEvent`, `SweepEvent`, `SweepWarning`, `RunStatus`, `StopReason`, `ModelState` and `RunnerShutdown`, and the structs that hosts read, such as `SweepRecord`, `SweepReport`, `ResultCounts`, `Manifest`, `ManifestModelCode`, `Demand`, `PassBindings` and `HostWork`.
- `#[non_exhaustive]` marks the types built through `new`: `SweepOptions`, `SweepRunOptions`, `BenchmarkSettings`, `TestDeviceRequest`, `ModelMetadata`, `TimeScale` and `FireCounts`.
  `CodeDiagnostic` carries it and is built through `error` and `warning`, and `RecordedBuild` through its `From` impls and `engine`.
  `SimulationViews` carries it as well, and `Simulation::views` returns it.
  So does each spec type behind `runtime-wgsl`, such as `GpuAgentSpec`, `GpuGridSpec`, `ShaderSpec`, `EntryDeclarations`, `GridRule` and `RuleState`, with `GpuBufferInfo` and `GpuPassInfo` in henad-core.
  `SideTable` has a private field instead of the attribute.
  A new hook of `AgentHooks` or `GridHooks` takes a default body.
  `#[non_exhaustive]` also marks the types that are lists by nature: the error enums `SetupError`, `ExportError`, `ModelSetError`, `ModelLookupError`, `ShaderBuildError` and `ModelFileError`, `AppOpening`, `OpenAt`, `ModelCheck`, `SkipReason`, `Structure`, `ModelFile`, `CodeOrigin`, `DiagnosticSeverity`, `PassKind` and `RuleDeclaration`.
  `ExploreError` and `SweepOutput` carry it as well, since their variants differ between targets.
  `FaultKind` carries it too, and gains a variant when the engine learns to report a new kind of fault.
  So do the benchmark's `BenchmarkEvent`, `BenchmarkReport` and `RepetitionReport`.
  henad-graph carries it on nearly every public struct and enum, and its other structs keep a private field.
  The structs `PortRef`, `MemberName`, `NodeBody`, `ResolvedInput`, `ResolvedOutput`, `PlacedPart`, `PartPlace` and `SentenceChip` and the enums `Rate` and `OtherwiseRepeat` are the exceptions, and gain a field or a variant in a breaking release only.
- The output of `henad-cli --list`, `--params` and `--params --json`, the benchmark's `--json` lines, the spec TOML, `manifest.json` and the CSV tables form a separate contract, changed only with a note in the CHANGELOG.
  A new optional field is additive.
- Model files form a contract of the same kind.
  A patch release reads every model file that its 0.x writes: `format = "henad-model"` at `format_version` 1, the kinds `gpu_grid`, `graph` and `sheet`, node library 1 with the node kinds and limits that `crates/henad-graph/library.lock` records, and sheet `version` 1.
  Every table of a model file but a graph's `[editor]` region rejects a key it does not know, so a file that uses a key added in a patch release does not open in an earlier patch release of the same 0.x.
  A model's code identity hashes a grid rule's canonical text, a graph's semantic text, or for a sheet the semantic text of the graph it lowers to.
  A change to that text for an unchanged file, such as a new canonical form or a new lowering, ships only with a note in the CHANGELOG.
  Resume, search resume and merge then reject every results folder that the earlier text wrote.

Versions move in lockstep with caret requirements.
With one version per release, every combination that a user can resolve is one that Henad has built and tested together, and a model library is compatible with one Henad 0.x at a time.
