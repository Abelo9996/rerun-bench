"""End-to-end through the CLI with the mock adapter (free, offline, deterministic)."""

import json
import re

import pytest

from rerun_bench import cli
from rerun_bench.adapters.claude import ClaudeAdapter

from .conftest import TASKS_DIR


def run_cli(*args):
    return cli.main(["--tasks-dir", str(TASKS_DIR), *args])


N_TASKS = sum(1 for p in TASKS_DIR.iterdir() if (p / "task.toml").is_file())


def test_list(capsys):
    assert run_cli("list") == 0
    out = capsys.readouterr().out
    assert "fix-failing-test" in out and f"{N_TASKS} tasks" in out
    assert "--agent mock" in out, "list ends with a free next step"


def test_help_runs():
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0


def test_mock_run_and_reports(tmp_path, capsys):
    out = tmp_path / "results"
    assert (
        run_cli(
            "run",
            "--agent",
            "mock",
            "--tasks",
            "all",
            "--runs",
            "3",
            "--out",
            str(out),
            "--run-id",
            "a",
            "--quiet",
        )
        == 0
    )
    assert (
        run_cli(
            "run",
            "--agent",
            "mock",
            "--model",
            "weak",
            "--agent-opt",
            "pass_prob=0.3",
            "--tasks",
            "tag:refactor,edit-config",
            "--runs",
            "4",
            "--out",
            str(out),
            "--run-id",
            "b",
            "--quiet",
            "--jobs",
            "3",
            "--no-report",
        )
        == 0
    )
    capsys.readouterr()

    runs = [json.loads(x) for x in (out / "a" / "runs.jsonl").read_text().splitlines()]
    assert len(runs) == 3 * N_TASKS
    meta = json.loads((out / "a" / "meta.json").read_text())
    assert meta["agent"] == "mock" and meta["runs_per_task"] == 3 and meta["cli_version"]
    for r in runs:
        assert (out / "a" / r["diff_path"]).is_file()
        if r["passed"]:
            assert r["lines_added"] + r["lines_removed"] > 0
    # Interleaved order: run 0 of every task precedes any run 1.
    assert [r["run_index"] for r in runs[:N_TASKS]] == [0] * N_TASKS

    assert run_cli("report", str(out), "--format", "json", "-o", str(tmp_path / "r.json")) == 0
    rep = json.loads((tmp_path / "r.json").read_text())
    assert {e["run_id"] for e in rep["entries"]} == {"a", "b"}
    b = next(e for e in rep["entries"] if e["run_id"] == "b")
    # One k for every row, so the rows are comparable: the smallest runs per task (a has 3).
    assert rep["k"] == 3 and b["metrics"]["n_tasks"] == 3 and b["metrics"]["k"] == 3
    assert (
        run_cli("report", str(out / "b"), "--format", "json", "-o", str(tmp_path / "b.json")) == 0
    )
    assert json.loads((tmp_path / "b.json").read_text())["entries"][0]["metrics"]["k"] == 4

    assert run_cli("report", str(out), "--format", "md") == 0
    md = capsys.readouterr().out
    assert "## Reliability" in md and "mock / weak" in md and "edit-config" in md
    assert "pass^3" in md and "## Comparison" in md

    html_path = tmp_path / "r.html"
    assert run_cli("report", str(out), "--format", "html", "-o", str(html_path)) == 0
    html = html_path.read_text()
    assert html.startswith("<!doctype html>") and "<style>" in html and "<script>" in html
    assert not re.search(r"src=[\"']?(https?:)?//", html), "report must be self-contained"
    assert "<link" not in html
    assert "leaderboard" in html and "minimal-fix" in html


def test_mock_run_is_reproducible(tmp_path, capsys):
    for rid in ("x", "y"):
        run_cli(
            "run",
            "--agent",
            "mock",
            "--tasks",
            "edit-config,minimal-fix",
            "--runs",
            "4",
            "--out",
            str(tmp_path),
            "--run-id",
            rid,
            "--quiet",
            "--no-report",
            "--seed",
            "7",
        )
    capsys.readouterr()

    def key(rid):
        rows = [json.loads(x) for x in (tmp_path / rid / "runs.jsonl").read_text().splitlines()]
        return [(r["task_id"], r["run_index"], r["passed"], r["cost_usd"]) for r in rows]

    assert key("x") == key("y")


def test_real_agent_requires_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ClaudeAdapter, "available", lambda self: True)
    called = []
    monkeypatch.setattr(ClaudeAdapter, "run", lambda *a, **k: called.append(1))
    code = run_cli("run", "--agent", "claude", "--runs", "1", "--out", str(tmp_path))
    assert code == 3 and not called
    assert "--yes" in capsys.readouterr().err


def test_errors(tmp_path, capsys):
    assert run_cli("run", "--agent", "mock", "--tasks", "nope", "--out", str(tmp_path)) == 2
    assert run_cli("report", str(tmp_path / "missing")) == 2
    assert run_cli("report", str(tmp_path)) == 2


def test_verify_tasks_command(capsys):
    assert run_cli("verify-tasks", "--tasks", "edit-config") == 0
    assert "ok" in capsys.readouterr().out


def test_existing_run_id_is_refused(tmp_path, capsys):
    args = (
        "run",
        "--agent",
        "mock",
        "--tasks",
        "edit-config",
        "--runs",
        "1",
        "--out",
        str(tmp_path),
        "--quiet",
        "--no-report",
    )
    assert run_cli(*args, "--run-id", "dup") == 0
    assert run_cli(*args, "--run-id", "dup") == 2


def test_auto_run_ids_do_not_collide(tmp_path):
    from rerun_bench import tasks as tasks_mod
    from rerun_bench.adapters import get_adapter
    from rerun_bench.runner import RunPlan, run_benchmark

    t = tasks_mod.select(tasks_mod.discover(TASKS_DIR), "edit-config")
    a = get_adapter("mock")
    d1 = run_benchmark(a, RunPlan(t, 1), tmp_path)
    d2 = run_benchmark(a, RunPlan(t, 1), tmp_path)
    assert d1 != d2 and d1.is_dir() and d2.is_dir()


def test_adapter_exception_is_recorded(tmp_path, monkeypatch):
    from rerun_bench import tasks as tasks_mod
    from rerun_bench.adapters.mock import MockAdapter
    from rerun_bench.runner import RunPlan, run_benchmark

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(MockAdapter, "run", boom)
    t = tasks_mod.select(tasks_mod.discover(TASKS_DIR), "edit-config")
    d = run_benchmark(MockAdapter(), RunPlan(t, 2), tmp_path)
    rows = [json.loads(x) for x in (d / "runs.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and all("boom" in r["agent_error"] and not r["passed"] for r in rows)
    assert all(r["agent_stdout_tail"] == "" and r["agent_stderr_tail"] == "" for r in rows)


def test_resume_runs_only_missing_pairs(tmp_path, capsys):
    args = ["run", "--agent", "mock", "--tasks", "edit-config,minimal-fix", "--out", str(tmp_path)]
    args += ["--run-id", "r", "--quiet", "--no-report"]
    assert run_cli(*args, "--runs", "1") == 0
    runs = tmp_path / "r" / "runs.jsonl"
    first = runs.read_text().splitlines()
    assert len(first) == 2
    # Simulate an interrupted write: a truncated trailing line.
    runs.write_text("\n".join(first) + "\n" + first[0][:40], encoding="utf-8")
    assert run_cli(*args, "--runs", "3", "--resume") == 0
    rows = [json.loads(x) for x in runs.read_text().splitlines()]
    pairs = sorted((r["task_id"], r["run_index"]) for r in rows)
    assert pairs == sorted((t, i) for t in ("edit-config", "minimal-fix") for i in range(3))
    assert [json.loads(x) for x in first] == rows[:2], "existing runs are kept as they were"
    meta = json.loads((tmp_path / "r" / "meta.json").read_text())
    assert meta["runs_per_task"] == 3 and len(meta["resumed_at"]) == 1
    assert run_cli(*args, "--runs", "3", "--resume") == 0
    assert len(runs.read_text().splitlines()) == 6, "nothing left to run"


def test_resume_refuses_a_different_agent_or_model(tmp_path, capsys):
    base = ["run", "--agent", "mock", "--tasks", "edit-config", "--runs", "1"]
    base += ["--out", str(tmp_path), "--run-id", "r", "--quiet", "--no-report"]
    assert run_cli(*base) == 0
    assert run_cli(*base, "--model", "other", "--resume") == 2
    assert "cannot resume" in capsys.readouterr().err
    assert run_cli("run", "--agent", "mock", "--resume", "--out", str(tmp_path)) == 2


def test_verify_output_has_no_local_paths(tmp_path):
    from pathlib import Path

    from rerun_bench.runner import _scrub_paths

    ws_dir = tmp_path / "rerun-bench-x" / "workspace"
    task_root = tmp_path / "tasks" / "t"
    home = Path.home()
    text = f"File {ws_dir}/a.py\n{task_root}/verify.py\n{home}/.venv/bin/python\n"
    out = _scrub_paths(text, ws_dir, task_root)
    assert str(tmp_path) not in out and str(home) not in out
    assert "<workspace>/a.py" in out and "<task>/verify.py" in out and "~/.venv" in out


def test_report_after_resuming_a_subset_of_tasks(tmp_path, capsys):
    base = ["run", "--agent", "mock", "--out", str(tmp_path), "--quiet", "--no-report"]
    for name, repeated in (
        ("left", "edit-config"),
        ("right", "minimal-fix"),
        ("copy", "edit-config"),
    ):
        args = [*base, "--run-id", name]
        assert run_cli(*args, "--tasks", "edit-config,minimal-fix", "--runs", "1") == 0
        assert run_cli(*args, "--tasks", repeated, "--runs", "3", "--resume") == 0

    capsys.readouterr()
    assert run_cli("report", str(tmp_path), "--format", "json") == 0
    report = json.loads(capsys.readouterr().out)
    for entry in report["entries"]:
        assert entry["planned_runs"] == entry["metrics"]["n_runs"] == 4
    for pair in report["comparison"]:
        assert pair["same_tasks"]
        assert pair["same_runs_per_task"] == ("right" not in (pair["a"], pair["b"]))

    assert run_cli("report", str(tmp_path), "--format", "text") == 0
    text = " ".join(capsys.readouterr().out.split())
    assert "Incomplete:" not in text
    assert "not directly comparable" in text
    target = tmp_path / "card.svg"
    assert run_cli("card", str(tmp_path), "-o", str(target)) == 0
    svg = target.read_text(encoding="utf-8")
    assert "1 run each" not in svg


def test_report_names_invalid_archived_metadata(tmp_path, capsys):
    result = tmp_path / "old-result"
    result.mkdir()
    metadata = result / "meta.json"
    (result / "runs.jsonl").write_text("{}", encoding="utf-8")
    report = tmp_path / "report.html"
    for invalid in ('{"tasks":', "[]"):
        metadata.write_text(invalid, encoding="utf-8")
        assert run_cli("report", str(tmp_path), "-o", str(report)) == 2
        error = capsys.readouterr().err
        assert str(metadata) in error and "result metadata" in error
        assert not report.exists()
