#!/usr/bin/env python3
"""Comprehensive verification suite for MiniJudge (OS-CA3)."""

import csv
import math
import os
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "minijudge"
WORKLOADS = ROOT / "workloads"

RESULTS_HEADER = [
    "id", "user", "accepted", "cpu", "mem", "gpu", "worker",
    "queue_ms", "resource_ms", "run_ms", "total_ms", "commit_wait_ms",
]
SUMMARY_HEADER = [
    "input", "rejected", "completed", "accepted", "bad_reads", "reads",
    "elapsed_ms", "full_elapsed_ms", "throughput", "mean_queue_ms",
    "mean_resource_ms", "mean_commit_wait_ms", "workers", "queue", "slots",
    "cpu", "mem", "gpu", "mode", "board",
]
EVENTS_HEADER = ["time_ms", "event", "id", "thread", "a", "b", "c"]


def run_cmd(args, expect_ok=True):
    proc = subprocess.run(
        [str(BIN)] + args,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"Command failed (rc={proc.returncode}): {args}\nstderr:\n{proc.stderr}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"Expected non-zero exit code for: {args}")
    return proc


def load_input_csv(path: Path):
    rows = []
    with open(path, newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            rows.append({k: int(v) for k, v in row.items()})
    return rows


def verify_run(out_dir: Path, input_csv: Path, cfg: dict):
    input_rows = load_input_csv(input_csv)
    cap_cpu = cfg.get("cpu", 8)
    cap_mem = cfg.get("mem", 16)
    cap_gpu = cfg.get("gpu", 2)
    q_cap = cfg.get("queue", 4)
    slots_cap = cfg.get("slots", 3)
    workers = cfg.get("workers", 8)
    mode = cfg.get("mode", "multi")
    board = cfg.get("board", "rw")

    expected_feasible = {
        r["id"]: r
        for r in input_rows
        if r["cpu"] <= cap_cpu and r["mem"] <= cap_mem and r["gpu"] <= cap_gpu
    }
    expected_rejected = {
        r["id"]: r for r in input_rows if r["id"] not in expected_feasible
    }

    # --- 1. summary.csv ---
    with open(out_dir / "summary.csv", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == SUMMARY_HEADER, f"Bad summary header: {rows[0]}"
    assert len(rows) == 2, f"Expected 1 data row in summary.csv, got {len(rows) - 1}"
    s = dict(zip(SUMMARY_HEADER, rows[1]))

    assert int(s["input"]) == len(input_rows)
    assert int(s["rejected"]) == len(expected_rejected)
    assert int(s["completed"]) == len(expected_feasible)
    assert int(s["input"]) == int(s["rejected"]) + int(s["completed"])
    assert int(s["accepted"]) == sum(r["accepted"] for r in expected_feasible.values())
    assert int(s["bad_reads"]) == 0, f"bad_reads != 0: {s['bad_reads']}"
    assert int(s["reads"]) >= 0
    elapsed = float(s["elapsed_ms"])
    full_elapsed = float(s["full_elapsed_ms"])
    assert elapsed >= 0.0 and full_elapsed >= elapsed - 1e-6
    assert int(s["workers"]) == workers
    assert int(s["queue"]) == q_cap
    assert int(s["slots"]) == slots_cap
    assert int(s["cpu"]) == cap_cpu
    assert int(s["mem"]) == cap_mem
    assert int(s["gpu"]) == cap_gpu
    assert s["mode"] == mode
    assert s["board"] == board

    # --- 2. results.csv ---
    with open(out_dir / "results.csv", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == RESULTS_HEADER, f"Bad results header: {rows[0]}"
    res_rows = [dict(zip(RESULTS_HEADER, r)) for r in rows[1:]]
    assert len(res_rows) == len(expected_feasible)

    seen_res_ids = set()
    sum_q = sum_r = sum_c = 0.0
    for r in res_rows:
        sid = int(r["id"])
        assert sid in expected_feasible, f"Unexpected id {sid} in results.csv"
        assert sid not in seen_res_ids, f"Duplicate id {sid} in results.csv"
        seen_res_ids.add(sid)
        orig = expected_feasible[sid]
        assert int(r["user"]) == orig["user"]
        assert int(r["accepted"]) == orig["accepted"]
        assert int(r["cpu"]) == orig["cpu"]
        assert int(r["mem"]) == orig["mem"]
        assert int(r["gpu"]) == orig["gpu"]
        assert 0 <= int(r["worker"]) < workers
        qm = float(r["queue_ms"])
        rm = float(r["resource_ms"])
        runm = float(r["run_ms"])
        totm = float(r["total_ms"])
        cwm = float(r["commit_wait_ms"])
        assert qm >= 0 and rm >= 0 and runm >= 0 and totm >= 0 and cwm >= 0
        assert abs((qm + rm + runm) - totm) <= 0.01, (
            f"total_ms mismatch for id={sid}: {qm}+{rm}+{runm} vs {totm}"
        )
        sum_q += qm
        sum_r += rm
        sum_c += cwm

    assert seen_res_ids == set(expected_feasible.keys())

    if len(res_rows) > 0:
        n = len(res_rows)
        assert abs(float(s["mean_queue_ms"]) - sum_q / n) <= 0.01
        assert abs(float(s["mean_resource_ms"]) - sum_r / n) <= 0.01
        assert abs(float(s["mean_commit_wait_ms"]) - sum_c / n) <= 0.01
        expected_tp = 1000.0 * n / elapsed if elapsed > 0 else 0.0
        assert abs(float(s["throughput"]) - expected_tp) <= 0.5
    else:
        assert float(s["throughput"]) == 0.0
        assert float(s["mean_queue_ms"]) == 0.0
        assert float(s["mean_resource_ms"]) == 0.0
        assert float(s["mean_commit_wait_ms"]) == 0.0

    # --- 3. events.csv ---
    with open(out_dir / "events.csv", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == EVENTS_HEADER, f"Bad events header: {rows[0]}"

    prev_t = -1.0
    fifo = deque()
    poison_enq = 0
    poison_deq = 0
    active_slots = 0
    used_cpu = used_mem = used_gpu = 0
    readers = writing = waiting = 0
    rejected_events = set()
    job_stage = {}  # id -> last stage index

    STAGE_ORDER = [
        "submit",
        "enqueue",
        "dequeue",
        "request",
        "cap_acquire",
        "run_start",
        "run_end",
        "cap_release",
        "commit",
    ]
    stage_idx = {name: i for i, name in enumerate(STAGE_ORDER)}

    def advance_stage(sid, stage_name):
        idx = stage_idx[stage_name]
        prev = job_stage.get(sid, -1)
        assert idx == prev + 1, (
            f"Job {sid} lifecycle violation: prev={prev} -> {stage_name}({idx})"
        )
        job_stage[sid] = idx

    for row_num, raw in enumerate(rows[1:], start=2):
        t = float(raw[0])
        ev = raw[1]
        sid = int(raw[2])
        tid = int(raw[3])
        a, b, c = int(raw[4]), int(raw[5]), int(raw[6])

        assert t >= prev_t - 1e-9, f"Non-monotonic time at line {row_num}: {t} < {prev_t}"
        prev_t = t

        if ev == "reject":
            assert sid in expected_rejected, f"Unexpected reject for id={sid}"
            assert sid not in rejected_events
            rejected_events.add(sid)
            assert (a, b, c) == (0, 0, 0)
        elif ev == "submit":
            assert sid in expected_feasible
            assert (a, b, c) == (0, 0, 0)
            advance_stage(sid, "submit")
        elif ev == "enqueue":
            if sid == -1:
                assert tid == -1, f"Poison enqueue must have thread=-1, got {tid}"
                poison_enq += 1
            else:
                advance_stage(sid, "enqueue")
            fifo.append(sid)
            assert a == len(fifo), f"Enqueue size mismatch: logged {a}, actual {len(fifo)}"
            assert 0 <= a <= q_cap, f"Queue overflow: {a} > {q_cap}"
            assert (b, c) == (0, 0)
        elif ev == "dequeue":
            assert 0 <= tid < workers
            popped = fifo.popleft()
            assert popped == sid, f"FIFO violation: expected {popped}, got {sid}"
            assert a == len(fifo), f"Dequeue size mismatch: logged {a}, actual {len(fifo)}"
            assert 0 <= a <= q_cap
            assert (b, c) == (0, 0)
            if sid == -1:
                poison_deq += 1
            else:
                advance_stage(sid, "dequeue")
        elif ev == "request":
            orig = expected_feasible[sid]
            assert (a, b, c) == (orig["cpu"], orig["mem"], orig["gpu"])
            advance_stage(sid, "request")
        elif ev == "slot_acquire":
            assert mode == "slots"
            active_slots += 1
            assert a == active_slots and 0 <= active_slots <= slots_cap
            assert (b, c) == (0, 0)
            advance_stage(sid, "cap_acquire")
        elif ev == "slot_release":
            assert mode == "slots"
            active_slots -= 1
            assert a == active_slots and 0 <= active_slots <= slots_cap
            assert (b, c) == (0, 0)
            advance_stage(sid, "cap_release")
        elif ev == "resource_wait":
            assert mode == "multi"
            orig = expected_feasible[sid]
            assert (a, b, c) == (orig["cpu"], orig["mem"], orig["gpu"])
        elif ev == "resource_acquire":
            assert mode == "multi"
            orig = expected_feasible[sid]
            used_cpu += orig["cpu"]
            used_mem += orig["mem"]
            used_gpu += orig["gpu"]
            assert (a, b, c) == (used_cpu, used_mem, used_gpu)
            assert 0 <= used_cpu <= cap_cpu
            assert 0 <= used_mem <= cap_mem
            assert 0 <= used_gpu <= cap_gpu
            advance_stage(sid, "cap_acquire")
        elif ev == "resource_release":
            assert mode == "multi"
            orig = expected_feasible[sid]
            used_cpu -= orig["cpu"]
            used_mem -= orig["mem"]
            used_gpu -= orig["gpu"]
            assert (a, b, c) == (used_cpu, used_mem, used_gpu)
            assert 0 <= used_cpu <= cap_cpu
            assert 0 <= used_mem <= cap_mem
            assert 0 <= used_gpu <= cap_gpu
            advance_stage(sid, "cap_release")
        elif ev == "run_start":
            assert (a, b, c) == (0, 0, 0)
            advance_stage(sid, "run_start")
        elif ev == "run_end":
            assert (a, b, c) == (0, 0, 0)
            advance_stage(sid, "run_end")
        elif ev == "write_wait":
            assert board == "rw", "write_wait must only appear in rw mode"
            assert sid == -1
            waiting += 1
            assert (a, b, c) == (readers, writing, waiting)
        elif ev == "write_enter":
            assert sid == -1
            assert writing == 0 and readers == 0, (
                f"write_enter while readers={readers}, writing={writing}"
            )
            if board == "rw":
                waiting -= 1
                assert waiting >= 0
            else:
                assert c == 0
            writing = 1
            assert (a, b, c) == (readers, writing, waiting)
        elif ev == "write_exit":
            assert sid == -1
            assert writing == 1 and readers == 0
            writing = 0
            assert (a, b, c) == (readers, writing, waiting)
        elif ev == "read_enter":
            assert sid == -1
            assert writing == 0, f"read_enter while writing==1"
            if board == "rw":
                assert waiting == 0, f"Writer-preference violated: read_enter while waiting={waiting}"
            else:
                assert readers == 0 and c == 0, f"global mode concurrent reader: readers={readers}"
            readers += 1
            assert (a, b, c) == (readers, writing, waiting)
        elif ev == "read_exit":
            assert sid == -1
            assert writing == 0 and readers > 0
            readers -= 1
            assert (a, b, c) == (readers, writing, waiting)
        elif ev == "commit":
            assert writing == 1 and readers == 0, "commit outside exclusive write lock"
            orig = expected_feasible[sid]
            assert (a, b, c) == (orig["accepted"], 0, 0)
            advance_stage(sid, "commit")
        else:
            raise AssertionError(f"Unknown event type: {ev}")

    assert rejected_events == set(expected_rejected.keys())
    assert len(fifo) == 0, f"Queue not empty at shutdown: {len(fifo)}"
    assert poison_enq == workers and poison_deq == workers
    assert active_slots == 0
    assert (used_cpu, used_mem, used_gpu) == (0, 0, 0)
    assert (readers, writing, waiting) == (0, 0, 0)
    for sid in expected_feasible:
        assert job_stage.get(sid) == len(STAGE_ORDER) - 1, (
            f"Job {sid} did not complete full lifecycle: {job_stage.get(sid)}"
        )


def test_counter():
    print("[1/5] Testing ./minijudge counter (10 repetitions)...")
    for _ in range(10):
        proc = run_cmd(["counter"])
        assert proc.stdout.strip() == "Expected=2000 Broken=1000 Fixed=2000 FetchAdd=2000", (
            f"Unexpected counter output: {proc.stdout!r}"
        )
    run_cmd(["counter", "extra"], expect_ok=False)


def test_cli_validation():
    print("[2/5] Testing CLI validation...")
    bad_invocations = [
        ["--unknown"],
        ["--input"],
        ["--mode", "invalid"],
        ["--board", "shared"],
        ["--producers", "0"],
        ["--workers", "0"],
        ["--queue", "0"],
        ["--slots", "0"],
        ["--cpu", "0"],
        ["--mem", "0"],
        ["--readers", "-1"],
        ["--read-ms", "-1"],
        ["--gpu", "-1"],
        ["--workers", "abc"],
    ]
    for args in bad_invocations:
        run_cmd(args, expect_ok=False)


def test_csv_validation(tmp: Path):
    print("[3/5] Testing CSV input validation...")
    bad_csvs = {
        "empty_file.csv": "",
        "bad_header.csv": "id,user,cpu,mem,gpu,dur,accepted\n1,1,1,1,0,1,1\n",
        "bad_cols.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,1\n",
        "extra_col.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,1,1,0\n",
        "quoted.csv": 'id,user,cpu,mem,gpu,duration_ms,accepted\n"1",1,1,1,0,1,1\n',
        "non_int.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1.5,1,0,1,1\n",
        "zero_id.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n0,1,1,1,0,1,1\n",
        "zero_user.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,0,1,1,0,1,1\n",
        "neg_cpu.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,-1,1,0,1,1\n",
        "neg_dur.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,-5,1\n",
        "bad_acc.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,1,2\n",
        "dup_id.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,1,1\n1,2,1,1,0,1,0\n",
        "mid_blank.csv": "id,user,cpu,mem,gpu,duration_ms,accepted\n1,1,1,1,0,1,1\n\n2,2,1,1,0,1,0\n",
    }
    for name, content in bad_csvs.items():
        p = tmp / name
        p.write_text(content)
        run_cmd(["--input", str(p), "--out", str(tmp / f"out_{name}")], expect_ok=False)
    run_cmd(["--input", str(tmp / "does_not_exist.csv"), "--out", str(tmp / "out_none")], expect_ok=False)


def test_required_edge_cases(tmp: Path):
    print("[4/5] Testing required edge cases (empty, invalid, queue=1, gpu=0)...")
    cases = [
        ("empty_rw", WORKLOADS / "empty.csv", {"mode": "multi", "board": "rw", "readers": 3}),
        ("empty_no_readers", WORKLOADS / "empty.csv", {"mode": "slots", "board": "global", "readers": 0}),
        ("invalid_default", WORKLOADS / "invalid.csv", {"mode": "multi", "board": "rw"}),
        ("invalid_slots", WORKLOADS / "invalid.csv", {"mode": "slots", "board": "global"}),
        ("queue1_burst", WORKLOADS / "burst.csv", {"mode": "slots", "board": "global", "queue": 1, "workers": 8}),
        ("gpu0_mixed", WORKLOADS / "mixed.csv", {"mode": "multi", "board": "rw", "gpu": 0}),
        ("read_ms_0_rw", WORKLOADS / "mixed.csv", {"mode": "multi", "board": "rw", "readers": 6, "read_ms": 0}),
    ]
    for name, csv_path, cfg in cases:
        out = tmp / name
        args = ["--input", str(csv_path), "--out", str(out)]
        for k, v in cfg.items():
            args += [f"--{k.replace('_', '-')}", str(v)]
        run_cmd(args)
        verify_run(out, csv_path, cfg)


def test_all_four_mode_board_combos(tmp: Path):
    print("[5/5] Testing all 4 (mode x board) combinations...")
    for mode in ("slots", "multi"):
        for board in ("global", "rw"):
            cfg = {"mode": mode, "board": board, "readers": 4, "read_ms": 5}
            out = tmp / f"combo_{mode}_{board}"
            args = [
                "--input", str(WORKLOADS / "mixed.csv"),
                "--out", str(out),
                "--mode", mode,
                "--board", board,
                "--readers", "4",
                "--read-ms", "5",
            ]
            run_cmd(args)
            verify_run(out, WORKLOADS / "mixed.csv", cfg)


def main():
    assert BIN.exists(), f"Binary not found: {BIN} (run make first)"
    with tempfile.TemporaryDirectory(prefix="minijudge_verify_") as td:
        tmp = Path(td)
        test_counter()
        test_cli_validation()
        test_csv_validation(tmp)
        test_required_edge_cases(tmp)
        test_all_four_mode_board_combos(tmp)
    print("ALL VERIFICATION CHECKS PASSED!")


if __name__ == "__main__":
    main()
