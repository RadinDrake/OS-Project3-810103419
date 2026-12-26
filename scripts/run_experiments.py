#!/usr/bin/env python3
"""Run all OS-CA3 required experiments (3 runs each) and compute medians."""

import csv
import json
import statistics
import subprocess
import sys
from pathlib import Path

from verify import verify_run

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "minijudge"
RUNS_DIR = ROOT / "runs"
WORKLOADS = ROOT / "workloads"

EXPERIMENTS = [
    # Group A: Queue=1 & Worker scaling
    (
        "q1",
        "burst.csv",
        {"queue": 1, "workers": 8, "mode": "slots", "board": "global"},
    ),
    (
        "w1",
        "light.csv",
        {"mode": "slots", "board": "global", "readers": 0, "queue": 4, "slots": 3, "workers": 1},
    ),
    (
        "w4",
        "light.csv",
        {"mode": "slots", "board": "global", "readers": 0, "queue": 4, "slots": 3, "workers": 4},
    ),
    (
        "w8",
        "light.csv",
        {"mode": "slots", "board": "global", "readers": 0, "queue": 4, "slots": 3, "workers": 8},
    ),
    # Group B: Resource bottleneck
    (
        "gpu1",
        "gpu_busy.csv",
        {"mode": "multi", "board": "global", "gpu": 1},
    ),
    (
        "gpu2",
        "gpu_busy.csv",
        {"mode": "multi", "board": "global", "gpu": 2},
    ),
    (
        "cpu16",
        "gpu_busy.csv",
        {"mode": "multi", "board": "global", "gpu": 1, "cpu": 16},
    ),
    (
        "mixed",
        "mixed.csv",
        {"mode": "multi", "board": "rw"},
    ),
    # Group C: Scoreboard global vs rw
    (
        "global15",
        "mixed.csv",
        {"mode": "multi", "board": "global", "readers": 6, "read_ms": 15},
    ),
    (
        "rw15",
        "mixed.csv",
        {"mode": "multi", "board": "rw", "readers": 6, "read_ms": 15},
    ),
    (
        "global0",
        "mixed.csv",
        {"mode": "multi", "board": "global", "readers": 6, "read_ms": 0},
    ),
    (
        "rw0",
        "mixed.csv",
        {"mode": "multi", "board": "rw", "readers": 6, "read_ms": 0},
    ),
]

EDGE_CASES = [
    ("edge_empty", "empty.csv", {"mode": "multi", "board": "rw"}),
    ("edge_invalid", "invalid.csv", {"mode": "multi", "board": "rw"}),
    ("edge_gpu0", "mixed.csv", {"mode": "multi", "board": "rw", "gpu": 0}),
]


def parse_run_metrics(out_dir: Path):
    with open(out_dir / "summary.csv", newline="") as f:
        s = next(csv.DictReader(f))

    max_readers = 0
    max_queue = 0
    max_slots = 0
    with open(out_dir / "events.csv", newline="") as f:
        for row in csv.DictReader(f):
            ev = row["event"]
            a = int(row["a"])
            if ev == "read_enter" and a > max_readers:
                max_readers = a
            elif ev == "enqueue" and a > max_queue:
                max_queue = a
            elif ev == "slot_acquire" and a > max_slots:
                max_slots = a

    light_res = []
    med_res = []
    heavy_res = []
    with open(out_dir / "results.csv", newline="") as f:
        for row in csv.DictReader(f):
            key = (int(row["cpu"]), int(row["mem"]), int(row["gpu"]))
            rm = float(row["resource_ms"])
            if key == (1, 2, 0):
                light_res.append(rm)
            elif key == (3, 4, 0):
                med_res.append(rm)
            elif key == (2, 6, 1):
                heavy_res.append(rm)

    metrics = {
        "input": int(s["input"]),
        "rejected": int(s["rejected"]),
        "completed": int(s["completed"]),
        "accepted": int(s["accepted"]),
        "bad_reads": int(s["bad_reads"]),
        "reads": int(s["reads"]),
        "elapsed_ms": float(s["elapsed_ms"]),
        "full_elapsed_ms": float(s["full_elapsed_ms"]),
        "throughput": float(s["throughput"]),
        "mean_queue_ms": float(s["mean_queue_ms"]),
        "mean_resource_ms": float(s["mean_resource_ms"]),
        "mean_commit_wait_ms": float(s["mean_commit_wait_ms"]),
        "max_concurrent_readers": max_readers,
        "max_queue_size": max_queue,
        "max_active_slots": max_slots,
    }
    if light_res:
        metrics["mean_resource_ms_light"] = statistics.mean(light_res)
    if med_res:
        metrics["mean_resource_ms_medium"] = statistics.mean(med_res)
    if heavy_res:
        metrics["mean_resource_ms_heavy"] = statistics.mean(heavy_res)
    return metrics


def execute_one(out_dir: Path, workload_file: str, cfg: dict):
    csv_path = WORKLOADS / workload_file
    args = [str(BIN), "--input", str(csv_path), "--out", str(out_dir)]
    for k, v in cfg.items():
        args += [f"--{k.replace('_', '-')}", str(v)]
    proc = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"Run failed for {out_dir}: {proc.stderr}")
    verify_run(out_dir, csv_path, cfg)
    return parse_run_metrics(out_dir)


def main():
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    summary_data = {"counter": [], "experiments": {}, "edge_cases": {}}

    # Counter runs (3x)
    for _ in range(3):
        proc = subprocess.run([str(BIN), "counter"], cwd=str(ROOT), capture_output=True, text=True)
        assert proc.returncode == 0
        summary_data["counter"].append(proc.stdout.strip())
    print("Counter:", summary_data["counter"][0])

    for name, workload, cfg in EXPERIMENTS:
        runs = []
        for rep in range(1, 4):
            out_dir = RUNS_DIR / f"{name}_r{rep}"
            m = execute_one(out_dir, workload, cfg)
            runs.append(m)
        keys = runs[0].keys()
        medians = {k: round(statistics.median(r[k] for r in runs), 3) for k in keys}
        summary_data["experiments"][name] = {
            "workload": workload,
            "config": cfg,
            "runs": runs,
            "median": medians,
        }
        print(
            f"[OK] {name:10s} | completed={int(medians['completed']):3d} "
            f"elapsed={medians['elapsed_ms']:7.2f}ms "
            f"tp={medians['throughput']:6.2f}/s "
            f"res_wait={medians['mean_resource_ms']:6.2f}ms "
            f"commit_wait={medians['mean_commit_wait_ms']:5.3f}ms "
            f"max_readers={int(medians['max_concurrent_readers'])}"
        )

    for name, workload, cfg in EDGE_CASES:
        out_dir = RUNS_DIR / name
        m = execute_one(out_dir, workload, cfg)
        summary_data["edge_cases"][name] = {
            "workload": workload,
            "config": cfg,
            "metrics": m,
        }
        print(
            f"[EDGE] {name:12s} | input={m['input']} rejected={m['rejected']} "
            f"completed={m['completed']} accepted={m['accepted']} bad_reads={m['bad_reads']}"
        )

    out_json = RUNS_DIR / "experiment_medians.json"
    out_json.write_text(json.dumps(summary_data, indent=2))
    print(f"\nSaved experiment summary to {out_json}")


if __name__ == "__main__":
    main()
