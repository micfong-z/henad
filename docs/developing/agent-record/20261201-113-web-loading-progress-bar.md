---
date: 2026-12-01
title: "A download progress bar for the web app"
description: "The web app's loading spinner is replaced by a progress bar with the share of the wasm module downloaded, through Trunk's data-initializer hook. Trunk measures the wasm file before wasm-opt runs, so a post_build hook writes the size of the file that ships into the page. Checked in headless Chrome on a throttled release build, through the service worker, and with the download aborted."
icon: material/progress-download
status: ai-generated
model: claude-opus-5-5 (Claude Code)
issue: "none, a quality-of-life request for the web app"
state: "the loading bar, its loader module and the size hook, checked on two release builds in headless Chrome"
baseline_commit: 57bbb4f7
delta_state: "committed on `master` after `57bbb4f7` as `feat: web loading progress bar`"
---

# A download progress bar for the web app

> The maintainer asked how to replace the web build's spinner with a progress bar showing the actual loading percentage, then asked for it to be built.
> Trunk's `data-initializer` hook reports the bytes of the wasm module as they arrive, and a small module fills a bar with them.
> Trunk measures the wasm file before wasm-opt runs, and in a release build its total was 36.9 MB for a 28.5 MB file.
> Left alone, the bar would have stopped at 77% and jumped.
> A `post_build` hook now writes the size of the file that ships into the page.

## State before

`master` was at `57bbb4f7`.
`index.html` showed "Loading" over a CSS spinner inside the `loading_text` element, which henad-app's `start_web` removes once the app has started.
Trunk's default loader awaits the wasm module without a catch, so a module that failed to load left the spinner turning.

## What was done

### The bar

`index.html` names `assets/loader.mjs` in the `data-initializer` attribute of its `rel="rust"` link, and holds a bar inside `loading_text`: a track, a fill, a label and a line of detail below.
The bar takes the colours of the app's progress bars from `agents/ui.md`, MCS blue 700 on gray 800 with gray 50 text and square corners, and the detail line is gray 400.
Inside `loading_text`, the bar goes when `start_web` removes the element or writes a failure into it, and the note on cross-origin isolation still appends below it.
The `.centered` text is now 16px instead of 24px.
The only text left at 24px was `start_web`'s failure message, which now matches the isolation note.

`assets/loader.mjs` returns Trunk's hooks.

- **Download.** `onProgress` sets the fill and reads "Loading 42%", with "11.4 of 27.2 MB" below, in megabytes of 1024 squared as henad-core's `fmt_bytes` counts them.
- **Starting.** At 100% the label reads Starting, the detail line clears, and the full bar pulses until `start_web` removes it. Nothing reports progress in that stage, and the percentage stops at the download.
- **Failure.** `onFailure` logs the error and replaces the bar with "The app failed to load: ..." and the error's message. Trunk passes the error to the hook and does not throw it.

### The size Trunk writes into the page

Trunk 0.21.14 measures `wasm_size` inside `wasm_bindgen_build` (`src/pipelines/rust/mod.rs:723`), and runs wasm-opt after it (`mod.rs:385`).
`final_digest` does not measure the file again, and 0.22.2 and Trunk's `main` keep the same order.
In this build the file was 36,860,097 bytes before wasm-opt and 28,516,775 bytes as shipped.

`current` counts the bytes of the response body after the browser has removed its compression.
The file size is therefore the right total.
`Content-Length` would be the compressed size, 11.5 MB for this file under gzip.
Trunk's guide says the total comes from `Content-Length`, but the code passes the size it measured at build time.

`scripts/web_wasm_size.sh` runs as a `post_build` hook from `Trunk.toml`, after Trunk has written `index.html` to its staging folder and before it moves the folder to `dist`.
It replaces the size in the page's `__trunkInitializer(init, '<wasm>', <size>, ...)` call with the size of the staged wasm file.
It fails the build unless the page holds exactly one such call, which guards a Trunk upgrade that changes the call's form.
The hook runs on every Trunk build: `build_web.sh serve`, CI's `web` job and the Vercel deploy.

### Checks

- The hook on hand-made staging folders: one call is rewritten, no call and two calls fail the build, and a public URL of `/henad/` still finds the file.
- `build_web.sh build --release` twice, with the size in `dist/index.html` equal to the size of `dist/henad-app_bg.wasm` both times.
- Playwright on the installed Chrome, headless, with `dist` served with the cross-origin isolation headers and the wasm gzip-compressed.
  - Throttled to 2.5 MB/s, the label rose by 1% steps from 1% to 99%, read Starting at 5.46 s, and the app replaced the page at 6.79 s, with no console errors.
  - A reload through the service worker, at a rate of 4 MB/s set by the server, showed 60 percentages rising from 0% to 99%, the `loading-pulse` animation in Starting, and the app started.
    Chrome's page throttle does not apply to the service worker's own fetches, so this check rate-limits on the server.
  - With the wasm request aborted, the page read "The app failed to load: Failed to fetch".

```
CHANGELOG.md                                    the loading bar under Unreleased
Trunk.toml                                      the post_build hook
agents/ci-and-release.md                        the loading bar, its loader and the hook, a Trunk bump keeps the call
assets/loader.mjs                               new: Trunk's initializer, fills the bar
docs/developing/agent-record/20261201-113-…     this record
index.html                                      the bar inside loading_text, data-initializer, 16px text
scripts/web_wasm_size.sh                        new: writes the size of the shipped wasm into the page
zensical.toml                                   this record's nav entry
```

## State after

The changes are one commit on `master` after `57bbb4f7`, `feat: web loading progress bar`.
No Rust changed.
`./check.sh --quick` passes.
Its last step, a debug `build_web.sh build`, ran the hook too, on an 88.9 MB wasm file that no wasm-opt had touched.
`zensical build` builds this record.

## Issues found & future directions

- **Trunk's size.** Measuring the file after wasm-opt is a small change in Trunk's `mod.rs`. An upstream issue or pull request would let the hook go. Nothing has been filed.
- **A connection that drops partway.** Trunk's wrapper does not catch a failed `reader.read()`, so the stream never ends and `onFailure` is never called. The bar then stops where it was. A timer in the loader that notes a download with no bytes for some seconds would cover it.
- **The template.** `templates/model-project/index.html` keeps its plain "Loading…" text. Giving it the bar adds a loader file and a hook to every user project, and that is the maintainer's call.
- **`agents/henad-app.md` is at 39,653 characters**, within 350 of the 40k limit for a topic file. The loading bar's notes went into `agents/ci-and-release.md` beside the web build for that reason. The next addition to `henad-app.md` needs the split by subsystem that `AGENTS.md` asks for.
- **Not exercised.** Vercel's real responses, which may use brotli where the test server used gzip, and Firefox and Safari.
- **The Starting stage.** It took 1.3 s in headless Chrome on an Apple Silicon Mac, and it has not been measured in Firefox, Safari or on slower machines. If it turns out long, `start_web` could set the label at each step, such as starting threads and starting the GPU.

<!-- ─────────────────────────────────────────────────────────────────────────
     EVERYTHING BELOW THIS LINE IS WRITTEN BY THE HUMAN MAINTAINER.
     Agents: do not edit, summarise, reformat, or regenerate this section.
     ───────────────────────────────────────────────────────────────────── -->

## Manual notes (human)
