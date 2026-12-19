"""Compare DOMs, typed Git Trees and polygon extraction as separate workloads."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

import polygon
from common import coordinates, corpus
from github import check_schema, drivers, expected, layouts
from load_guard import LoadGuard
from scans import compact_inputs, cutoff_inputs, integer_inputs, scale_inputs, suffix_inputs
from run import GO, RASON, ROOT, SERDE, canonical, invoke, measure

RUST = ROOT / "build/peers/release/serde-bench"
CPP = ROOT / "build/simdjson-bench"


def typed(mode):
    option = "github" if mode == "owned" else "github-borrow"
    return {
        **drivers(mode),
        "simdjson": (CPP, option),
        "sonic": (RUST, "sonic-" + option),
        "simd": (RUST, "simd-" + option),
        "inplace": (RUST, "simd-" + option + "-inplace"),
    }


def dom(name):
    # The extra Rust binary enables serde_json/float_roundtrip for Canada.
    return {
        "rason": (RASON, "parse"),
        "document": (RASON, "document"),
        "serde": (RUST if name.endswith("-canada") else SERDE, "parse"),
        "go": (GO, "exact" if name.endswith("-twitter") else "parse"),
        "simdjson": (CPP, "dom"),
        "sonic": (RUST, "sonic-dom"),
        "simd": (RUST, "simd-dom"),
        "inplace": (RUST, "simd-dom-inplace"),
        "simd_view": (RUST, "simd-borrow"),
        "view_ip": (RUST, "simd-borrow-inplace"),
    }


GENERATED_POLYGONS = {
    "compact": compact_inputs,
    "suffixes": suffix_inputs, "integers": integer_inputs, "scale": scale_inputs, "cutoffs": cutoff_inputs,
}
COORDINATE_SUITES = ("coordinates", "polygon", "stages", *GENERATED_POLYGONS)


def coordinate_drivers(suite="coordinates"):
    if suite == "stages":
        return {
            "rason": (RASON, "polygon"),
            "indexed": (RASON, "coordinates"),
            "project": (RASON, "project"),
            "collect": (RASON, "collect"),
        }
    if suite == "polygon" or suite in GENERATED_POLYGONS:
        return {
            "rason": (RASON, "polygon"),
            "indexed": (RASON, "coordinates"),
            "serde": (RUST, "polygon"),
            "go": (GO, "polygon"),
            "simdjson": (CPP, "polygon"),
            "sonic": (RUST, "sonic-polygon"),
            "simd": (RUST, "simd-polygon"),
        }
    if suite != "coordinates":
        raise ValueError(f"unknown coordinate suite {suite}")
    return {
        "rason": (RASON, "coordinates"),
        "serde": (RUST, "coordinates"),
        "go": (GO, "coordinates"),
        "simdjson": (CPP, "coordinates"),
        "sonic": (RUST, "sonic-coordinates"),
        "simd": (RUST, "simd-coordinates"),
    }


def coordinate_cases(suite="coordinates", seed=42):
    if suite in GENERATED_POLYGONS:
        for name, data in GENERATED_POLYGONS[suite](seed):
            yield "polygon/" + name, data, coordinate_drivers(suite)
        return
    for name, data in corpus():
        if name.endswith("-canada"):
            yield suite + "/" + name, data, coordinate_drivers(suite)


def cases(seed):
    for name, data in corpus():
        yield "dom/" + name, data, dom(name)
    for mode in ("owned", "borrowed"):
        for name, data in layouts(seed):
            yield mode + "/" + name, data, typed(mode)


def differing_leaves(a, b):
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        return sum(differing_leaves(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return sum(differing_leaves(x, y) for x, y in zip(a, b))
    if isinstance(a, (list, dict)) or isinstance(b, (list, dict)):
        raise ValueError("different document structure")
    return int(a != b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    suites = parser.add_mutually_exclusive_group()
    suites.add_argument("--coordinates", dest="suite", action="store_const", const="coordinates",
                        help="measure DOM construction and extraction of all Canada coordinates")
    suites.add_argument("--polygon", dest="suite", action="store_const", const="polygon",
                        help="compare typed polygon decoders with an indexed Rason control")
    suites.add_argument("--compact", dest="suite", action="store_const", const="compact",
                        help="sweep short integers and move the point within nine-digit coefficients")
    suites.add_argument("--cutoffs", dest="suite", action="store_const", const="cutoffs",
                        help="compare polygon drivers around the decimal and binary conversion limits")
    suites.add_argument("--scale", dest="suite", action="store_const", const="scale",
                        help="compare polygon drivers on signed 19- and 20-digit decimals")
    suites.add_argument("--integers", dest="suite", action="store_const", const="integers",
                        help="compare polygon drivers on 15 to 20 digit integers decoded to binary64")
    suites.add_argument("--suffixes", dest="suite", action="store_const", const="suffixes",
                        help="compare polygon drivers on dense fractions up to 2048 places")
    suites.add_argument("--stages", dest="suite", action="store_const", const="stages",
                        help="measure Rason polygon decoding and prepared-input controls")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--cycles", type=int, default=2, help="full driver order rotations")
    parser.add_argument("--ms", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--max-busy", type=int, help="retry timed samples above this many active CPUs")
    parser.add_argument("--busy-timeout", type=int, default=300, metavar="SECONDS",
                        help="time limit for retrying a sample with --max-busy (default 300)")
    parser.add_argument("--out", type=Path, default=ROOT / "build/peers.json")
    args = parser.parse_args()
    if min(args.cycles, args.ms) < 1:
        parser.error("cycles and ms must be positive")
    if args.max_busy is not None and args.max_busy < 2:
        parser.error("max-busy should allow for the benchmark CPU")
    if args.busy_timeout < 1:
        parser.error("busy-timeout must be positive")
    guard = LoadGuard(args.max_busy, timeout=args.busy_timeout) if args.max_busy else None
    os.sched_setaffinity(0, {args.cpu})
    settings = dict(cpu=args.cpu, cycles=args.cycles, ms=args.ms, seed=args.seed,
                    reverse=args.reverse, max_busy=args.max_busy,
                    only=args.suite or "peers")
    if guard:
        settings["min_child_share"] = guard.min_share
        settings["busy_timeout"] = guard.timeout
    if args.suite:
        inputs = coordinate_cases(args.suite, args.seed)
        binaries = (RASON,) if args.suite == "stages" else (RASON, GO, RUST, CPP)
        settings["negative_zero"] = {
            name: polygon.probe(invoke(driver, polygon.PROBE))
            for name, driver in coordinate_drivers(args.suite).items()
        }
        print("Negative zero probe", settings["negative_zero"], flush=True)
    else:
        check_schema(typed)
        inputs = cases(args.seed)
        binaries = (RASON, GO, SERDE, RUST, CPP)
    settings["binary_sha256"] = {
        path.name if path != RUST else "peers-rust": hashlib.sha256(path.read_bytes()).hexdigest()
        for path in binaries
    }
    if args.suite != "stages":
        settings["simdjson"] = subprocess.check_output(
            ["pkg-config", "--modversion", "simdjson"], text=True).strip()
    reference = "indexed" if args.suite == "stages" else "serde"
    report = {"settings": settings, "cases": {}}
    previous = None
    unit = "µs/document" if args.suite == "stages" else "MB/s"
    for label, data, group in inputs:
        if previous != list(group):
            print(unit.ljust(25), *(f"{name:>10}" for name in group), flush=True)
            previous = list(group)
        order = dict(reversed(list(group.items()))) if args.reverse else group
        if args.suite:
            normalize = None
            want = polygon.reference(data)
        else:
            normalize = coordinates if label.endswith("-canada") else canonical
            want = {"canonical": normalize(data)} if label.startswith("dom/") else expected(data)
        retries = guard.retries if guard else 0
        result = measure(order, data, want, args.cycles * len(group), args.ms,
                         normalize=normalize, sample=guard or invoke, reference=reference)
        if guard:
            result["load_retries"] = guard.retries - retries
        if args.suite:
            result.update(polygon.metadata(want))
        elif label.endswith("-canada"):
            result["serde_default_differences"] = differing_leaves(
                want["canonical"], coordinates(invoke((SERDE, "parse"), data)))
        report["cases"][label] = result
        rows = result["measurements"]
        values = (rows[d]["ns_doc"] / 1000 if args.suite == "stages" else rows[d]["MB_s"]
                  for d in group)
        print(f"{label:25}", *(f"{v:10.1f}" for v in values), flush=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
