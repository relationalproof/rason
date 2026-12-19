"""Collect Linux user-space instruction and branch counts for bit-checked polygons."""

import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

import polygon
from peers import coordinate_cases
from run import RASON, invoke
from scans import fraction_inputs


EVENTS = ("instructions:u", "branches:u")
WITH_MISSES = EVENTS + ("branch-misses:u",)


def counters(output, events=EVENTS):
    rows = {}
    for row in csv.reader(output.splitlines()):
        if len(row) >= 3 and row[2] in events:
            if row[2] in rows or len(row) < 5 or row[4] != "100.00":
                raise ValueError(f"duplicate or multiplexed counter: {row}")
            rows[row[2]] = int(row[0])
    if set(rows) != set(events) or any(rows[key] <= 0 for key in EVENTS):
        raise ValueError(f"incomplete perf output: {output}")
    if not 0 <= rows.get("branch-misses:u", 0) <= rows["branches:u"]:
        raise ValueError("invalid branch miss count")
    return tuple(rows[e] for e in events)


def collect(driver, data, expected, cpu, count, events=EVENTS):
    if invoke(driver, data) != expected:
        raise ValueError(f"{driver} disagrees with the expected output")
    result = subprocess.run(
        ["perf", "stat", "-x,", "-e", ",".join(events), "--",
         "taskset", "-c", str(cpu), *driver, str(count)],
        input=data, capture_output=True, check=True, env=dict(os.environ, LC_ALL="C"), timeout=180)
    return counters(result.stderr.decode(), events)


def workloads(before, seed, *, tails=False):
    if before is None:
        if tails:
            raise ValueError("tail widths require a revision comparison")
        yield from coordinate_cases("polygon")
    else:
        drivers = {"before": (before.resolve(), "polygon"), "rason": (RASON, "polygon")}
        for name, data in fraction_inputs(seed, tails=tails):
            yield "polygon/" + name, data, drivers


COLUMNS = ("fixture", "driver", "cpu", "iterations", "binary_sha256", "input_sha256",
           "output_sha256", "instructions_u", "branches_u")


def audit(source, seed, *, tails=False):
    """Rebuild the fixtures and check that each comparison uses consistent binaries."""
    reader = csv.DictReader(source)
    if tuple(reader.fieldnames or ()) not in (COLUMNS, COLUMNS + ("branch_misses_u",)):
        raise ValueError("unexpected counter columns")
    rows = {}
    settings = set()
    for row in reader:
        key = row["fixture"], row["driver"]
        if key in rows or None in row or None in row.values():
            raise ValueError(f"duplicate or malformed row for {key}")
        if int(row["cpu"]) < 0 or min(int(row[k]) for k in ("iterations", "instructions_u", "branches_u")) < 1:
            raise ValueError(f"invalid counts for {key}")
        if not 0 <= int(row.get("branch_misses_u", 0)) <= int(row["branches_u"]):
            raise ValueError(f"invalid branch miss count for {key}")
        settings.add((row["cpu"], row["iterations"]))
        rows[key] = row
    if len(settings) != 1:
        raise ValueError("expected one CPU and iteration count")
    before = Path("before") if any(driver == "before" for _, driver in rows) else None
    binaries = {}
    for name, data, drivers in workloads(before, seed, tails=tails):
        inputs = hashlib.sha256(data).hexdigest()
        output = hashlib.sha256(polygon.reference(data)).hexdigest()
        for driver, (exe, _) in drivers.items():
            row = rows.pop((name, driver), None)
            if not row or (row["input_sha256"], row["output_sha256"]) != (inputs, output):
                raise ValueError(f"missing or inconsistent fixture for {name}/{driver}")
            digest = row["binary_sha256"]
            if not re.fullmatch("[0-9a-f]{64}", digest) or binaries.setdefault(exe, digest) != digest:
                raise ValueError(f"inconsistent binary hash for {name}/{driver}")
    if rows:
        raise ValueError("extra counter rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, help="check archived CSV without perf or executables")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--iterations", type=int, default=120)
    parser.add_argument("--before", type=Path, help="compare revisions on the fraction suite instead of peers")
    parser.add_argument("--seed", type=int, default=42, help="generated inputs in revision mode")
    parser.add_argument("--tails", action="store_true", help="use the expanded width sweep with --before or --audit")
    parser.add_argument("--misses", action="store_true", help="also collect user-space branch mispredictions")
    args = parser.parse_args()
    if args.tails and not (args.before or args.audit):
        parser.error("--tails needs --before or --audit")
    if args.audit:
        with args.audit.open(newline="") as source:
            audit(source, args.seed, tails=args.tails)
        print(f"Checked {args.audit}")
        return
    if args.iterations < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("choose a positive iteration count and an available CPU")
    out = csv.writer(sys.stdout, lineterminator="\n")
    events = WITH_MISSES if args.misses else EVENTS
    out.writerow(COLUMNS + ("branch_misses_u",) if args.misses else COLUMNS)
    for name, data, drivers in workloads(args.before, args.seed, tails=args.tails):
        expected = polygon.reference(data)
        for engine, driver in drivers.items():
            counts = collect(driver, data, expected, args.cpu, args.iterations, events)
            hashes = [hashlib.sha256(x).hexdigest() for x in (driver[0].read_bytes(), data, expected)]
            out.writerow((name, engine, args.cpu, args.iterations, *hashes, *counts))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
