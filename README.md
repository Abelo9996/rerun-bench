# rerun-bench

English | [简体中文](README.zh-CN.md)

[![CI](https://github.com/Abelo9996/rerun-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/Abelo9996/rerun-bench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

Coding agent benchmark for Git repositories. Replay a bug fix across multiple runs and see which tests pass consistently. Includes results from 4 projects.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/recorded-result.png">
  <img src="docs/workflow.gif" alt="The cachetools replay checks each repair across three runs and links the first passing patch." width="880">
</picture>

[Recorded cachetools runs](docs/mine-2026-10-23/cachetools/runs.jsonl) · [Compare all four projects](docs/mine-2026-10-23/) · [Download the interactive view](docs/recorded-result.html).

```sh
uvx rerun-bench mine .     # mine this repo's fix commits, replay them against your agent, lead with the flip
```

`rerun-bench mine` scans a git repository for past commits that fixed a bug and added or
changed a test, replays the top few as tasks against your agent, and leads with the flip:
which of your own fixes the agent reproduces reliably and which it flakes on. No task
authoring; it builds each task from the commit (workspace = the parent tree, hidden check =
that test). Point it at a local path, a git URL, or `owner/repo`.

In real runs on 2026-10-23, `rerun-bench mine` replayed mined fixes from four public
repositories with Claude Code (claude-opus-5-5): [cachetools](https://github.com/tkem/cachetools)
and [inflection](https://github.com/jpvanhal/inflection) (pure Python),
[furl](https://github.com/gruns/furl) (Python, dependencies installed with `uv pip install .`),
and [sindresorhus/slugify](https://github.com/sindresorhus/slugify) (JavaScript, `npm install`).
It reproduced every fix reliably: 30 of 30 runs passed, flip rate 0%, median cost $0.11 to
$0.24 per run. No fix flipped; when one does, the report shows the passing and failing run side
by side. Details: [docs/mine-2026-10-23](docs/mine-2026-10-23/README.md).


For a single test you keep seeing flake on:
`uvx rerun-bench from-test . tests/test_thing.py`. Or benchmark a fixed suite instead of your
own history (see [the 2026-10-06 study](#results) below):

```sh
uvx rerun-bench run --agent mock --runs 5     # free demo: simulated agent, no API key, about 30 s
uvx rerun-bench run --agent claude --runs 3   # real agent (or codex, opencode): shows the cost first, add --yes to start
```

Also available as a [Claude Code plugin](#install-as-a-claude-code-plugin), a
[Codex plugin](#install-as-a-codex-plugin), a [GitHub Action](#use-in-ci)
(`uses: Abelo9996/rerun-bench@v0`), and with Homebrew (`brew install abelo9996/tap/rerun-bench`).

![rerun-bench running the free mock agent 5 times on each of 10 tasks, then printing each task's pass and fail sequence, pass rate, flip rate and cost spread](docs/demo.gif)

Run the same coding task N times per agent and find out how often it succeeds, how often it
flips between pass and fail, and how much the bill varies from run to run.

Most coding-agent benchmarks (SWE-bench, Terminal-Bench and its harbor harness) report a
success rate from one attempt per task. That number hides what you live with day to day: the
agent that fixed the bug on Monday fails the same task on Tuesday, at twice the token cost.
rerun-bench runs tasks several times per agent, model and CLI version, then reports reliability
(pass^k, flip rate) and cost spread (coefficient of variation) next to the pass rate. Tasks
come either from your own git history (`mine`) or from a fixed suite (`run`).

The reliability framing follows Abel Yagubyan, "How Consistent Are LLM Agents? Measuring
Behavioral Reproducibility in Multi-Step Tool-Calling Pipelines" (arXiv:2605.28840).

## Mine your own repo

The replay uses past fixes and their tests. Plan with a dry run and then choose the agent and limits for the replay.

[Mine your own repo in the reference](docs/REFERENCE.md#mine-your-own-repo).

## Quickstart (free, about 30 seconds)

The `mock` adapter simulates an agent with a configurable pass probability and token usage. It
spends nothing and needs no API key, so you can see the whole pipeline before pointing it at a
paid agent.

```sh
uvx rerun-bench list
uvx rerun-bench run --agent mock --tasks all --runs 5 --out results/
uvx rerun-bench report results/ --format html -o report.html
```

The `run` command ends with a short summary and the next commands to try; `report.html` is
one self-contained page you can open or share. Mock runs are labeled simulated: their cost,
tokens and wall time are made up. Or install once with `uv tool install rerun-bench` (or
`pipx install rerun-bench`) and drop the `uvx` prefix.

Homebrew (macOS and Linux): `brew install abelo9996/tap/rerun-bench`, then run `rerun-bench list` without `uvx`.

After the first report you see in a terminal, rerun-bench prints one line asking for a GitHub
star, once per machine, and records that in your user state directory. It never prints it in
CI, when output is piped, or for `--format json`, and it sends nothing over the network. Turn
it off with `RERUN_BENCH_NO_STAR_PROMPT=1`.

## Install as a Claude Code plugin

[Install as a Claude Code plugin in the reference](docs/REFERENCE.md#install-as-a-claude-code-plugin).

## Install as a Codex plugin

[Install as a Codex plugin in the reference](docs/REFERENCE.md#install-as-a-codex-plugin).

## Run real agents

[Run real agents in the reference](docs/REFERENCE.md#run-real-agents).

## Use in CI

[Use in CI in the reference](docs/REFERENCE.md#use-in-ci).

## The lab

[The lab in the reference](docs/REFERENCE.md#the-lab).

## Results

[Results in the reference](docs/REFERENCE.md#results).

<a id="2026-10-06-10-runs-per-task"></a>
[2026-10-06: 10 runs per task](docs/REFERENCE.md#2026-10-06-10-runs-per-task)

<a id="2026-10-03-pilot"></a>
[2026-10-03: pilot](docs/REFERENCE.md#2026-10-03-pilot)

## Share card

[Share card in the reference](docs/REFERENCE.md#share-card).

## Example report

[Example report in the reference](docs/REFERENCE.md#example-report).

## Metrics

[Metrics in the reference](docs/REFERENCE.md#metrics).

## Task suite

[Task suite in the reference](docs/REFERENCE.md#task-suite).

## Add a task

[Add a task in the reference](docs/REFERENCE.md#add-a-task).

## Add an adapter

[Add an adapter in the reference](docs/REFERENCE.md#add-an-adapter).

## Agent skill

`skills/rerun-bench/SKILL.md` teaches a coding agent to run the benchmark and add tasks:

```sh
npx skills add Abelo9996/rerun-bench
```

## Roadmap

- Public leaderboard, refreshed on model launch days, built from the HTML report.
- Version-over-version tracking: the same model under successive CLI releases, with
  per-task significance tests.
- Paired comparisons between two result sets (Fisher exact per task, task-level bootstrap
  for the suite).
- More tasks in other languages, kept small, offline and deterministic.

## Related projects

- [nerf-watch](https://github.com/Abelo9996/nerf-watch): detects silent model and cost changes
  from your local agent logs.
- [snap-back](https://github.com/Abelo9996/snap-back): undo for any coding agent.

## Development

```sh
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run rerun-bench verify-tasks
```

MIT licensed. See [LICENSE](LICENSE).
