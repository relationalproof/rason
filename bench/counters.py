"""Collect Linux user-space instruction and branch counts for bit-checked polygons."""

import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import polygon
from peers import coordinate_cases
from run import RASON, invoke
from scans import fraction_inputs


def counters(output):
    events = ("instructions:u", "branches:u")
    rows = {}
    for row in csv.reader(output.splitlines()):
        if len(row) >= 3 and row[2] in events:
            if row[2] in rows or len(row) < 5 or row[4] != "100.00":
                raise ValueError(f"duplicate or multiplexed counter: {row}")
            rows[row[2]] = int(row[0])
    if set(rows) != set(events) or min(rows.values()) <= 0:
        raise ValueError(f"incomplete perf output: {output}")
    return tuple(rows[e] for e in events)


def collect(driver, data, expected, cpu, count):
    if invoke(driver, data) != expected:
        raise ValueError(f"{driver} disagrees with the expected output")
    result = subprocess.run(
        ["perf", "stat", "-x,", "-e", "instructions:u,branches:u", "--",
         "taskset", "-c", str(cpu), *driver, str(count)],
        input=data, capture_output=True, check=True, env=dict(os.environ, LC_ALL="C"), timeout=180)
    return counters(result.stderr.decode())


def workloads(before, seed):
    if before is None:
        yield from coordinate_cases("polygon")
    else:
        drivers = {"before": (before.resolve(), "polygon"), "rason": (RASON, "polygon")}
        for name, data in fraction_inputs(seed):
            yield "polygon/" + name, data, drivers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--iterations", type=int, default=120)
    parser.add_argument("--before", type=Path, help="compare revisions on the fraction suite instead of peers")
    parser.add_argument("--seed", type=int, default=42, help="generated inputs in revision mode")
    args = parser.parse_args()
    if args.iterations < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("choose a positive iteration count and an available CPU")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(("fixture", "driver", "cpu", "iterations", "binary_sha256", "input_sha256",
                  "output_sha256", "instructions_u", "branches_u"))
    for name, data, drivers in workloads(args.before, args.seed):
        expected = polygon.reference(data)
        for engine, driver in drivers.items():
            counts = collect(driver, data, expected, args.cpu, args.iterations)
            hashes = [hashlib.sha256(x).hexdigest() for x in (driver[0].read_bytes(), data, expected)]
            out.writerow((name, engine, args.cpu, args.iterations, *hashes, *counts))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
