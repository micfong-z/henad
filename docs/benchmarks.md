---
title: Benchmarks
description: What the shipped models reach, on what hardware, and how it was measured.
icon: material/speedometer
---

# Benchmarks

Here is the performance of Henad measured against other ABM frameworks, on the grid and agent [models](reference/models.md) shipped with Henad.
The following common frameworks for ABM are compared:

- [MASON 22](https://people.cs.gmu.edu/~eclab/projects/mason/) - a multiagent simulation library written in Java
- [Agents.jl](https://juliadynamics.github.io/Agents.jl/stable/) - an agent-based modeling framework in pure Julia
- [NetLogo](https://www.netlogo.org) - a multi-agent modeling software
- [Mesa](https://mesa.readthedocs.io/latest/) - an agent-based modeling framework in Python
- [krABMaga](https://krabmaga.github.io/) - a discrete events simulation engine for agent-based modeling in Rust

All data are tested on one rented machine, with a 16-core **AMD Ryzen 9 9950X3D** CPU (32 threads), 60 GB of RAM and an **NVIDIA RTX 4090** GPU, at Henad commit [`885a0d2`](https://github.com/micfong-z/henad/commit/885a0d2) on 25 November 2026.
The machine's container allowed 31 of the 32 threads, so Henad's all-cores rows ran on 31 threads, and every other engine ran on one.
Every engine ran in the same sweep, with the following population sizes and step counts:

| Model | Population | Warm-up steps | Timed steps |
|---|---|---|---|
| Game of Life, SIR | 64², 128², 256², 512², 1024², 2048², 4096² | 10 | 100 |
| Boids | 1k, 3k, 10k, 30k, 100k, 300k, 1M | 10 | 100 |
| Ant foraging | 2k, 6k, 20k, 60k, 200k | 20 | 200 |

## What the numbers measure

Every figure and table below shows a time per step: how long an engine takes to advance its model by one step.
Times are in microseconds (µs), milliseconds (ms) or seconds (s), to three significant figures, and lower is faster.

- A step updates every cell or agent once, by the rules in the [models reference](reference/models.md), and every engine runs the same rules.
- Before the sweep, each engine's version of each model was checked against Henad, and a version that fails its check is not timed.
  All of them passed.
  Game of Life must agree exactly on two patterns after 101 and 500 steps, boids within 1e-5 after one step, and ant foraging within a relative 1e-6 after four steps of a scenario with no random draws.
  SIR must pass an equivalence test at 95% on three summary statistics over 50 runs of each engine.
- Each population size runs 5 repetitions.
  Repetition *i* builds a fresh model with the seed 42 + *i*, runs the warm-up steps without timing them, and then times the timed steps.
- Only the loop of timed steps is timed, on each engine's own monotonic clock.
  Building the model, placing its initial population, the warm-up and teardown happen outside the timer.
- Agents.jl, MASON and NetLogo compile code while they run, so each runs one whole repetition untimed before the five.
- Henad's GPU row first runs 1000 untimed steps on a separate model, to compile its shaders and raise the GPU's clock.
  Its timer stops only once the GPU has finished every timed step.
- Each value is the median of the 5 repetitions' times, divided by the number of timed steps.
  In the figures, a vertical bar at each point spans the fastest and the slowest repetition.
  In 150 of the 184 points that finished, the slowest repetition is within 10% of the fastest, and the bar is hidden by its marker.
  At 64², MASON's first repetition takes up to about 5 times as long as the others, since the Java virtual machine is still compiling, and the median is not affected by it.
- "Over budget" means the 5 repetitions of one size took longer than 1000 seconds in total.
  The figures show the median of the repetitions that did finish, if any, as a hollow marker, and the tables show no time.
  "Not reached" means the size was not attempted, since a smaller one was over budget or failed.

Two results need reading with care.
On small sizes a GPU step costs mostly the fixed overhead of submitting work to the device, about 7 µs on this machine.
Henad's GPU time is therefore nearly flat up to 1024² in Game of Life, and a fast CPU engine can beat it, as Agents.jl and MASON do on SIR at 64².
In ant foraging no ant reaches the food within the 200 timed steps at any size, so what is timed is a random walk and a pass over the whole ground, the same in every engine.

[`benchmarks/method.md`](https://github.com/micfong-z/henad/blob/master/benchmarks/method.md) gives the full method, with each check and the differences between the engines' versions of the models.

## Results

### Game of Life

![Median time per step of Game of Life](assets/benchmarks/game_of_life_step_time-light.svg#only-light){ loading=lazy }
![Median time per step of Game of Life](assets/benchmarks/game_of_life_step_time-dark.svg#only-dark){ loading=lazy }

--8<-- "docs/assets/benchmarks/tables/time_game_of_life.snippet"

### SIR

![Median time per step of SIR](assets/benchmarks/sir_step_time-light.svg#only-light){ loading=lazy }
![Median time per step of SIR](assets/benchmarks/sir_step_time-dark.svg#only-dark){ loading=lazy }

--8<-- "docs/assets/benchmarks/tables/time_sir.snippet"

### Boids

![Median time per step of Boids](assets/benchmarks/boids_step_time-light.svg#only-light){ loading=lazy }
![Median time per step of Boids](assets/benchmarks/boids_step_time-dark.svg#only-dark){ loading=lazy }

--8<-- "docs/assets/benchmarks/tables/time_boids.snippet"

### Ant foraging

![Median time per step of ant foraging](assets/benchmarks/ants_step_time-light.svg#only-light){ loading=lazy }
![Median time per step of ant foraging](assets/benchmarks/ants_step_time-dark.svg#only-dark){ loading=lazy }

--8<-- "docs/assets/benchmarks/tables/time_ants.snippet"

## Lines of code

How much each model costs to express, counting neither blanks nor comments.
Each column compares the engines on one model.
Henad's files also declare parameters, statistics, actions and a palette, and NetLogo's hold the scenario setup as well as the rule.

--8<-- "docs/assets/benchmarks/tables/loc.snippet"

## Reproducing

See [`benchmarks/`](https://github.com/micfong-z/henad/tree/master/benchmarks) for reproduction scripts and methods.
