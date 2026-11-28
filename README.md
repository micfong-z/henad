<img width="100%" alt="banner" src="https://github.com/user-attachments/assets/9d277d98-19ba-457d-b51c-8560a1251818" />

<a href="https://crates.io/crates/henad"><img alt="crates.io" src="https://img.shields.io/crates/v/henad"></a>
<a href="https://docs.rs/henad"><img alt="docs.rs" src="https://img.shields.io/docsrs/henad"></a>
<a href="https://github.com/micfong-z/henad/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/micfong-z/henad/ci.yml?branch=master&label=CI"></a>

---

**Henad** is a very fast agent-based modelling engine that aims to be the most powerful and flexible ABM engine on personal computers.

Try Henad on https://henad.micfong.space. Documentation is at https://micfong-z.github.io/henad/.

## Benchmarks

<p align="center">
  <picture align="center">
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/benchmarks/headline_game_of_life_readme-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/benchmarks/headline_game_of_life_readme-light.svg">
    <img alt="Median time per step of Game of Life on a 1024² grid, for each engine." src="docs/assets/benchmarks/headline_game_of_life_readme-light.svg" width="49%" align="top">
  </picture>
  <picture align="center">
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/benchmarks/boids_step_time_readme-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/benchmarks/boids_step_time_readme-light.svg">
    <img alt="Median time per step of Boids flocking, from 1,000 to 1,000,000 agents, for each engine." src="docs/assets/benchmarks/boids_step_time_readme-light.svg" width="49%" align="top">
  </picture>
</p>

<p align="center">
  <i>Median time per step on one machine, lower is faster. Left: Game of Life on a 1024&sup2; grid. Right: Boids flocking from 1,000 to 1,000,000 agents.</i>
</p>

See [Benchmarks](https://micfong-z.github.io/henad/benchmarks/) for more details.

## Screenshots

<img width="100%" alt="An SIR epidemic written as a sheet in the Editor, applied and run, then run again at a lower infection rate" src="https://github.com/user-attachments/assets/82567c05-778c-4929-babf-544ff86f4c9f" />

https://github.com/user-attachments/assets/ab81bb44-6278-475e-ae06-59e68444e85c

The video's two scale chapters, one million boids and five million ants, were recorded on an RTX 5090.

## Running Henad

Use any device with a CPU and optionally a GPU, and any OS that can build [wgpu](https://github.com/gfx-rs/wgpu).

> [!warning]
> CPU models run noticeably slower on WASM. GPU models appear to have similar performance compared to native builds.
>
> Consider running Henad natively for maximum performance.

### Installing

Install the app and the command line from crates.io, at the opt-level every Henad number is measured at:

```bash
cargo install --locked --config profile.release.opt-level=2 henad-app henad-cli
```

Then run the app, or a model headlessly with an id from `--list`:

```bash
henad-app
henad-cli --list
henad-cli boids --steps 100 --reps 3
```

### From a clone

```bash
cargo run --release --bin henad-app
cargo run --release --bin henad-cli -- boids --steps 100 --reps 3
```

### In a browser

The web build runs the same models on the same backends.

```bash
./scripts/build_web.sh serve --release   # http://localhost:8080
./scripts/build_web.sh build --release   # writes dist/
```

Use the build script rather than `trunk` directly.

The script requires the dated nightly the repository pins, with `rust-src`:

```bash
rustup toolchain install "$(cat templates/model-project/scripts/web-toolchain)" --profile minimal \
  --component rust-src,clippy --target wasm32-unknown-unknown
```

It also requires [Trunk](https://github.com/trunk-rs/trunk), at the release the repository pins:

```bash
cargo install --locked trunk --version "$(cat templates/model-project/scripts/trunk-version)"
```

## Your own models

A project of your own starts from the template in [`templates/model-project`](templates/model-project), with its own models, app, command line, web build, tests and CI, on the crates published to crates.io.
[Your own project](https://micfong-z.github.io/henad/guide/your-project/) fetches it, and the first-model guide adds models to it step by step.

A Rust program depends on the [`henad`](crates/henad) crate, which builds, steps and sweeps models and opens the app on a run.
[Using Henad from code](https://micfong-z.github.io/henad/guide/library/) walks through a program.

## Documentation

Full documentation is at https://micfong-z.github.io/henad/, covering installation, the example models, and how to write your own.
It is built from `docs/` with [Zensical](https://zensical.org):

```bash
uv run zensical serve
```

See [CHANGELOG.md](CHANGELOG.md) for changes between versions.

## License

Henad is licensed under [MIT](LICENSE-MIT) OR [Apache-2.0](LICENSE-APACHE), at your option. Bevy has an [excellent explanation](https://github.com/bevyengine/bevy/issues/2373) of what this means. Compiled distributions can additionally include third-party dependencies under their own terms; see the [third-party licenses](https://micfong-z.github.io/henad/license.html) page for more information.
