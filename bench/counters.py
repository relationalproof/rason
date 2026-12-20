"""Collect Linux user-space hardware counters for bit-checked polygons."""

import argparse
import csv
import hashlib
from itertools import islice
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

import polygon
from peers import coordinate_cases
from run import RASON, invoke
from scans import PEER_POLYGONS, POLYGON_SUITES, add_polygon_suites, cases as scan_cases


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


ROTATION_SUITES = (None, *PEER_POLYGONS)


def workloads(before, seed, *, suite=None, rotate=False, candidate=None):
    if candidate is not None and before is None:
        raise ValueError("a candidate requires a baseline")
    if suite is not None and suite not in POLYGON_SUITES:
        raise ValueError("unknown polygon suite")
    if rotate and (before or suite not in ROTATION_SUITES):
        raise ValueError("peer rotations require Canada or generated peer polygons")
    if before is None:
        if suite and not rotate:
            raise ValueError("numeric controls require a revision comparison")
        yield from coordinate_cases(suite or "polygon", seed)
    else:
        current = candidate.resolve() if candidate is not None else RASON
        drivers = {"before": (before.resolve(), "polygon"), "rason": (current, "polygon")}
        for name, data in scan_cases(seed, suite=suite or "fractions"):
            yield name, data, drivers


METADATA = ("fixture", "driver", "cpu", "iterations", "binary_sha256", "input_sha256", "output_sha256")
COUNT_KEYS = ("instructions_u", "branches_u", "branch_misses_u", "cycles_u")
COLUMNS = METADATA + COUNT_KEYS[:2]
PAIRED_COLUMNS = METADATA + COUNT_KEYS + ("pair",)
ROTATED_COLUMNS = METADATA + COUNT_KEYS + ("round",)


def order(drivers, pairs, *, rotate=False):
    if rotate:
        names = list(drivers)
        for i in range(len(names)):
            for name in names[i:] + names[:i]:
                yield i + 1, name
        return
    for i in range(pairs or 1):
        for name in (reversed(drivers) if i % 2 else drivers):
            yield i + 1, name


def audit(source, seed, *, suite=None, pairs=0, rotate=False, by_order=False):
    """Rebuild the fixtures and check that each comparison uses consistent binaries."""
    if by_order and not pairs:
        raise ValueError("order effects require paired counters")
    checked = checked_samples(source, seed, suite=suite, pairs=pairs, rotate=rotate)
    summaries = {}
    for name, samples in checked.items():
        if pairs:
            summaries[name] = paired_cycles(samples) if by_order else summarize(samples)
        elif rotate:
            summaries[name] = {
                driver: tuple(median(int(row[key]) for row in observations)
                              for key in COUNT_KEYS)
                for driver, observations in samples.items()
            }
    return summaries


def checked_samples(source, seed, *, suite, pairs, rotate):
    reader = csv.DictReader(source)
    headers = (PAIRED_COLUMNS,) if pairs else (COLUMNS, COLUMNS + ("branch_misses_u",))
    if rotate:
        if pairs or suite not in ROTATION_SUITES:
            raise ValueError("peer rotation cannot compare revisions")
        headers = (ROTATED_COLUMNS,)
    if tuple(reader.fieldnames or ()) not in headers:
        raise ValueError("unexpected counter columns")
    rows = {}
    settings = set()
    for row in reader:
        key = row["fixture"], row["driver"], row.get("round" if rotate else "pair", "1")
        if key in rows or None in row or None in row.values():
            raise ValueError(f"duplicate or malformed row for {key}")
        if int(row["cpu"]) < 0 or min(int(row[k]) for k in ("iterations", "instructions_u", "branches_u")) < 1:
            raise ValueError(f"invalid counts for {key}")
        if not 0 <= int(row.get("branch_misses_u", 0)) <= int(row["branches_u"]):
            raise ValueError(f"invalid branch miss count for {key}")
        if (pairs or rotate) and int(row["cycles_u"]) < 1:
            raise ValueError(f"invalid cycle count for {key}")
        settings.add((row["cpu"], row["iterations"]))
        rows[key] = row
    if len(settings) != 1:
        raise ValueError("expected one CPU and iteration count")
    before = Path("before") if any(driver == "before" for _, driver, _ in rows) else None
    if pairs and (not before or pairs < 2 or pairs % 2):
        raise ValueError("paired counters need two revisions and an even number of pairs")
    if rotate and before:
        raise ValueError("peer rotation cannot compare revisions")
    binaries = {}
    sequence = []
    checked = {}
    for name, data, drivers in workloads(before, seed, suite=suite, rotate=rotate):
        inputs = hashlib.sha256(data).hexdigest()
        output = hashlib.sha256(polygon.reference(data)).hexdigest()
        samples = {driver: [] for driver in drivers}
        for pair, driver in order(drivers, pairs, rotate=rotate):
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
        checked[name] = samples
    if len(rows) != len(sequence) or ((pairs or rotate) and list(rows) != sequence):
        raise ValueError("extra or misordered counter rows")
    return checked


def paired_cycles(samples):
    """Median relative change within each pair, split by which binary ran first."""
    changes = {"before": [], "rason": []}
    first = islice(order(samples, len(samples["before"])), 0, None, 2)
    for (_, driver), old, new in zip(first, samples["before"], samples["rason"], strict=True):
        changes[driver].append(int(new["cycles_u"]) / int(old["cycles_u"]) - 1)
    return (median(changes["before"] + changes["rason"]),
            median(changes["before"]), median(changes["rason"]))


def pool_pairs(archives, *, suite, pairs):
    """Join balanced runs of the same revisions before taking medians."""
    if not archives or pairs < 2 or pairs % 2:
        raise ValueError("pooling needs archives with an even number of pairs")
    seeds = set()
    combined = {}
    settings = {}
    for seed, path in archives:
        if seed in seeds:
            raise ValueError(f"duplicate seed {seed}")
        seeds.add(seed)
        with path.open(newline="") as source:
            run = checked_samples(source, seed, suite=suite, pairs=pairs, rotate=False)
        if combined and combined.keys() != run.keys():
            raise ValueError("different fixtures across seeds")
        for name, samples in run.items():
            group = combined.setdefault(name, {})
            for driver, rows in samples.items():
                config = rows[0]["binary_sha256"], rows[0]["iterations"]
                if settings.setdefault(driver, config) != config:
                    raise ValueError(f"different binaries or iterations for {driver}")
                # Every run has an even pair count and starts in the same order.
                group.setdefault(driver, []).extend(rows)
    return combined


def pool_lines(combined):
    yield "Paired change".ljust(32) + " instructions    cycles  before first  rason first  fewer cycles"
    for name, samples in combined.items():
        ins = median(int(new["instructions_u"]) / int(old["instructions_u"]) - 1
                     for old, new in zip(samples["before"], samples["rason"], strict=True))
        cycles, first, second = paired_cycles(samples)
        wins = sum(int(new["cycles_u"]) < int(old["cycles_u"])
                   for old, new in zip(samples["before"], samples["rason"], strict=True))
        yield (f"{name:32} {ins:+12.2%} {cycles:+9.2%} {first:+13.2%} {second:+12.2%}"
               f" {wins:6}/{len(samples['before'])}")


def summarize(samples):
    def counts(engine, key):
        return [int(row[key]) for row in samples[engine]]

    def change(key):
        base = median(counts("before", key))
        return median(counts("rason", key)) / base - 1 if base else None

    old = counts("before", "cycles_u")
    new = counts("rason", "cycles_u")
    return [change(key) for key in COUNT_KEYS], sum(n < o for n, o in zip(new, old, strict=True))


def rotation_lines(summaries):
    """Report ratios of per-driver medians, always within one fixture."""
    yield "Medians".ljust(37) + " instructions     branches       misses       cycles    ins/Direct cycles/Direct"
    for name, drivers in summaries.items():
        base_ins, _, _, base_cycles = drivers["rason"]
        for engine, counts in drivers.items():
            ins, _, _, cycles = counts
            fields = " ".join(f"{n:12,d}" for n in counts)
            yield (f"{name + '/' + engine:<37} {fields}"
                   f" {ins / base_ins:12.2f}× {cycles / base_cycles:12.2f}×")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, help="check archived CSV without perf or executables")
    parser.add_argument("--pool", action="append", nargs=2, metavar=("SEED", "CSV"),
                        help="audit and pool pairs across seeds, repeat once per archive")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--iterations", type=int, default=120)
    parser.add_argument("--before", type=Path, help="compare revisions on the fraction suite instead of peers")
    parser.add_argument("--candidate", type=Path, help="use a saved candidate executable with --before")
    parser.add_argument("--seed", type=int, default=42, help="seed for generated inputs")
    add_polygon_suites(parser.add_mutually_exclusive_group())
    parser.add_argument("--misses", action="store_true", help="also collect user-space branch mispredictions")
    parser.add_argument("--pairs", type=int, default=0, help="even number of alternating revision pairs with cycles")
    parser.add_argument("--by-order", action="store_true", help="audit paired cycle changes by execution order")
    parser.add_argument("--rotate", action="store_true", help="run peers once in each order position with cycles")
    args = parser.parse_args()
    if args.pool:
        if args.audit or args.rotate or args.before or args.candidate or args.by_order or not args.pairs:
            parser.error("--pool requires --pairs and a separate archive for each seed")
        try:
            archives = [(int(seed), Path(path)) for seed, path in args.pool]
            groups = pool_pairs(archives, suite=args.suite, pairs=args.pairs)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        for line in pool_lines(groups):
            print(line)
        return
    if args.by_order and not (args.pairs and args.audit):
        parser.error("--by-order needs --audit and --pairs")
    if args.candidate and (not args.before or args.audit):
        parser.error("--candidate requires --before and a live comparison")
    if args.rotate and (args.pairs or args.suite not in ROTATION_SUITES or args.before):
        parser.error("--rotate is for peer measurements only")
    if args.pairs and (args.pairs < 2 or args.pairs % 2 or not (args.before or args.audit)):
        parser.error("--pairs needs an even count of at least two and --before or --audit")
    if args.suite and not (args.before or args.audit or args.rotate):
        parser.error("numeric controls need --before or --audit")
    if args.audit:
        with args.audit.open(newline="") as source:
            summaries = audit(source, args.seed, suite=args.suite,
                              pairs=args.pairs, rotate=args.rotate, by_order=args.by_order)
        if args.by_order:
            print("Paired cycle change".ljust(30), "  all pairs  before first  rason first")
            for name, (total, old, new) in summaries.items():
                print(f"{name:30} {total:+11.2%} {old:+13.2%} {new:+12.2%}")
        elif args.rotate:
            for line in rotation_lines(summaries):
                print(line)
        elif summaries:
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
    if args.rotate:
        events, columns = PAIRED, ROTATED_COLUMNS
    out.writerow(columns)
    inputs = workloads(args.before, args.seed, suite=args.suite, rotate=args.rotate, candidate=args.candidate)
    for name, data, drivers in inputs:
        expected = polygon.reference(data)
        for pair, engine in order(drivers, args.pairs, rotate=args.rotate):
            driver = drivers[engine]
            counts = collect(driver, data, expected, args.cpu, args.iterations, events)
            hashes = [hashlib.sha256(x).hexdigest() for x in (driver[0].read_bytes(), data, expected)]
            row = (name, engine, args.cpu, args.iterations, *hashes, *counts)
            out.writerow((*row, pair) if args.pairs or args.rotate else row)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
