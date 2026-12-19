"""Collect Linux user-space instruction and branch counts for bit-checked polygons."""

import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

import polygon
from peers import coordinate_cases
from run import RASON, invoke
from scans import fraction_inputs


EVENTS = ("instructions:u", "branches:u")
WITH_MISSES = EVENTS + ("branch-misses:u",)
PAIRED = WITH_MISSES + ("cycles:u",)


def counters(output, events=EVENTS):
    rows = {}
    for row in csv.reader(output.splitlines()):
        if len(row) >= 3 and row[2] in events:
            if row[2] in rows or len(row) < 5 or row[4] != "100.00":
                raise ValueError(f"duplicate or multiplexed counter: {row}")
            rows[row[2]] = int(row[0])
    if set(rows) != set(events) or any(rows[key] <= 0 for key in events if key != "branch-misses:u"):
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


PAIRED_COLUMNS = COLUMNS + ("branch_misses_u", "cycles_u", "pair")


def order(drivers, pairs):
    for i in range(pairs or 1):
        for name in (reversed(drivers) if i % 2 else drivers):
            yield i + 1, name


def audit(source, seed, *, tails=False, pairs=0):
    """Rebuild the fixtures and check that each comparison uses consistent binaries."""
    reader = csv.DictReader(source)
    headers = (PAIRED_COLUMNS,) if pairs else (COLUMNS, COLUMNS + ("branch_misses_u",))
    if tuple(reader.fieldnames or ()) not in headers:
        raise ValueError("unexpected counter columns")
    rows = {}
    settings = set()
    for row in reader:
        key = row["fixture"], row["driver"], row.get("pair", "1")
        if key in rows or None in row or None in row.values():
            raise ValueError(f"duplicate or malformed row for {key}")
        if int(row["cpu"]) < 0 or min(int(row[k]) for k in ("iterations", "instructions_u", "branches_u")) < 1:
            raise ValueError(f"invalid counts for {key}")
        if not 0 <= int(row.get("branch_misses_u", 0)) <= int(row["branches_u"]):
            raise ValueError(f"invalid branch miss count for {key}")
        if pairs and int(row["cycles_u"]) < 1:
            raise ValueError(f"invalid cycle count for {key}")
        settings.add((row["cpu"], row["iterations"]))
        rows[key] = row
    if len(settings) != 1:
        raise ValueError("expected one CPU and iteration count")
    before = Path("before") if any(driver == "before" for _, driver, _ in rows) else None
    if pairs and (not before or pairs < 2 or pairs % 2):
        raise ValueError("paired counters need two revisions and an even number of pairs")
    binaries = {}
    sequence = []
    summaries = {}
    for name, data, drivers in workloads(before, seed, tails=tails):
        inputs = hashlib.sha256(data).hexdigest()
        output = hashlib.sha256(polygon.reference(data)).hexdigest()
        samples = {driver: [] for driver in drivers}
        for pair, driver in order(drivers, pairs):
            exe = drivers[driver][0]
            key = name, driver, str(pair)
            sequence.append(key)
            row = rows.get(key)
            if not row or (row["input_sha256"], row["output_sha256"]) != (inputs, output):
                raise ValueError(f"missing or inconsistent fixture for {name}/{driver}")
            digest = row["binary_sha256"]
            if not re.fullmatch("[0-9a-f]{64}", digest) or binaries.setdefault(exe, digest) != digest:
                raise ValueError(f"inconsistent binary hash for {name}/{driver}")
            samples[driver].append(row)
        if pairs:
            summaries[name] = summarize(samples)
    if len(rows) != len(sequence) or (pairs and list(rows) != sequence):
        raise ValueError("extra or misordered counter rows")
    return summaries


def summarize(samples):
    def counts(engine, key):
        return [int(row[key]) for row in samples[engine]]

    def change(key):
        base = median(counts("before", key))
        return median(counts("rason", key)) / base - 1 if base else None

    keys = ("instructions_u", "branches_u", "branch_misses_u", "cycles_u")
    old = counts("before", "cycles_u")
    new = counts("rason", "cycles_u")
    return [change(key) for key in keys], sum(n < o for n, o in zip(new, old, strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, help="check archived CSV without perf or executables")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--iterations", type=int, default=120)
    parser.add_argument("--before", type=Path, help="compare revisions on the fraction suite instead of peers")
    parser.add_argument("--seed", type=int, default=42, help="generated inputs in revision mode")
    parser.add_argument("--tails", action="store_true", help="use the expanded width sweep with --before or --audit")
    parser.add_argument("--misses", action="store_true", help="also collect user-space branch mispredictions")
    parser.add_argument("--pairs", type=int, default=0, help="even number of alternating revision pairs with cycles")
    args = parser.parse_args()
    if args.pairs and (args.pairs < 2 or args.pairs % 2 or not (args.before or args.audit)):
        parser.error("--pairs needs an even count of at least two and --before or --audit")
    if args.tails and not (args.before or args.audit):
        parser.error("--tails needs --before or --audit")
    if args.audit:
        with args.audit.open(newline="") as source:
            summaries = audit(source, args.seed, tails=args.tails, pairs=args.pairs)
        if summaries:
            print("Median change".ljust(26), "instructions branches   misses   cycles  fewer cycles")
            for name, (changes, wins) in summaries.items():
                fields = ["     n/a" if x is None else f"{x:+8.1%}" for x in changes]
                print(name.ljust(30), *fields, f"{wins:3}/{args.pairs}")
        print(f"Checked {args.audit}")
        return
    if args.iterations < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("choose a positive iteration count and an available CPU")
    out = csv.writer(sys.stdout, lineterminator="\n")
    events = WITH_MISSES if args.misses else EVENTS
    columns = COLUMNS + ("branch_misses_u",) if args.misses else COLUMNS
    if args.pairs:
        events, columns = PAIRED, PAIRED_COLUMNS
    out.writerow(columns)
    for name, data, drivers in workloads(args.before, args.seed, tails=args.tails):
        expected = polygon.reference(data)
        for pair, engine in order(drivers, args.pairs):
            driver = drivers[engine]
            counts = collect(driver, data, expected, args.cpu, args.iterations, events)
            hashes = [hashlib.sha256(x).hexdigest() for x in (driver[0].read_bytes(), data, expected)]
            row = (name, engine, args.cpu, args.iterations, *hashes, *counts)
            out.writerow((*row, pair) if args.pairs else row)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
