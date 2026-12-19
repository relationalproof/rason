"""Rebuild inputs and audit sample arithmetic without using the benchmark binaries."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import median

import polygon
from documents import inputs
from github import layouts
from peers import cases as peer_cases, coordinate_cases, coordinate_drivers, dom, typed
from run import arrays, trees
from scans import cases as scan_cases


def default_reference(settings):
    return {"scans": "before", "stages": "indexed"}.get(settings["only"], "serde")


def fixtures(settings):
    seed = settings["seed"]
    mode = settings["only"]
    if mode == "scans":
        legacy = "strings" if settings.get("strings") else "numbers"
        yield from scan_cases(seed, suite=settings.get("suite", legacy))
    if mode in ("coordinates", "polygon", "stages"):
        for label, data, _ in coordinate_cases(mode):
            yield label, data
    if mode == "peers":
        for label, data, _ in peer_cases(seed):
            yield label, data
    if mode == "github":
        for ownership in ("owned", "borrowed"):
            for name, data in layouts(seed):
                yield ownership + "/" + name, data
    if mode == "documents":
        yield from inputs(seed)
    if mode in (None, "bytes"):
        for name, data, _ in arrays(random.Random(seed)):
            yield "bytes/" + name, data
    if mode in (None, "parse"):
        for name, data in trees(seed):
            yield "parse/" + name, data
    if mode in (None, "write"):
        for name, data in trees(seed, padded=False):
            yield "write/" + name, data


def audit(report):
    settings = report["settings"]
    cases = report["cases"]
    checked = set()
    reference = default_reference(settings)
    for name, data in fixtures(settings):
        case = cases[name]
        if len(data) != case["input_bytes"] or hashlib.sha256(data).hexdigest() != case["sha256"]:
            raise ValueError(f"{name} input does not match this checkout")
        expected = {"rason", "serde", "go"}
        if settings["only"] in ("coordinates", "polygon", "stages"):
            expected = set(coordinate_drivers(settings["only"]))
            rounds = settings["cycles"] * len(expected)
            signs = settings["negative_zero"]
            if set(signs) != expected or set(signs.values()) - {"preserved", "positive"}:
                raise ValueError("invalid negative zero probe")
        elif settings["only"] == "peers":
            kind, layout = name.split("/", 1)
            group = dom(layout) if kind == "dom" else typed(kind)
            expected = set(group)
            rounds = settings["cycles"] * len(group)
            if name.endswith("-canada") and case["serde_default_differences"] < 0:
                raise ValueError(f"{name} invalid mismatch count")
        else:
            rounds = settings["rounds"]
        if settings["only"] == "scans":
            expected = {"rason", "before"}
        if settings["only"] in ("coordinates", "polygon", "stages") or (
                settings["only"] == "scans" and settings.get("suite") in ("floats", "fractions", "tails")):
            for key, value in polygon.metadata(polygon.reference(data)).items():
                if case[key] != value:
                    raise ValueError(f"{name} inconsistent {key}")
        if settings["only"] == "github":
            if name.startswith("borrowed/"):
                expected.remove("go")
            if settings["before"]:
                expected.add("before")
            if settings.get("control"):
                expected.add("control")
        if settings["only"] == "documents":
            expected.add("document")
            if settings["before"]:
                expected.add("before")
        if name.startswith("bytes/"):
            expected.update(("scalar", "rust_simd"))
        if set(case["measurements"]) != expected:
            raise ValueError(f"{name} has different drivers")
        times = {}
        for engine, row in case["measurements"].items():
            samples = row["ns"]
            if len(samples) != rounds or min(samples) <= 0 or row["iterations"] <= 0:
                raise ValueError(f"{name}/{engine} invalid samples")
            times[engine] = [sample / row["iterations"] for sample in samples]
            ns = median(times[engine])
            if not (math.isclose(ns, row["ns_doc"]) and math.isclose(len(data) * 1000 / ns, row["MB_s"])):
                raise ValueError(f"{name}/{engine} inconsistent timing or throughput")
        pairs = [s / r for s, r in zip(times[reference], times["rason"])]
        ratio = median(times[reference]) / median(times["rason"])
        if pairs != case["paired_speedups"] or not math.isclose(ratio, case["speedup"]):
            raise ValueError(f"{name} inconsistent ratios")
        checked.add(name)
    if checked != set(cases):
        raise ValueError("extra cases in report")
    if settings["only"] is None:
        hashes = {cases[mode + "/digits"]["sha256"] for mode in ("bytes", "parse", "write")}
        if len(hashes) != 1:
            raise ValueError("digit input mismatch between modes")


def comparison(case, engine, reference):
    rows = case["measurements"]
    baseline, candidate = rows[reference], rows[engine]
    ratio = baseline["ns_doc"] / candidate["ns_doc"]
    pairs = [(b / baseline["iterations"]) / (c / candidate["iterations"])
             for b, c in zip(baseline["ns"], candidate["ns"])]
    return ratio, pairs


def run_labels(reports):
    settings = [item["settings"] for item in reports]
    multiple_cpus = len({s.get("cpu") for s in settings}) > 1
    return [(f"CPU {s.get('cpu', '?')} " if multiple_cpus else "") + f"seed {s['seed']}" for s in settings]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--engine", default="rason")
    parser.add_argument("--reference")
    parser.add_argument("--group", help="Only compare cases with this prefix, e.g. dom or owned")
    metrics = parser.add_mutually_exclusive_group()
    metrics.add_argument("--throughput", action="store_true", help="Show every driver in MB/s")
    metrics.add_argument("--latency", action="store_true", help="Show every driver in µs/document")
    args = parser.parse_args()
    reports = [json.loads(path.read_text()) for path in args.reports]
    for report in reports:
        audit(report)
    if args.reference is None:
        args.reference = default_reference(reports[0]["settings"])
    cases = reports[0]["cases"]
    if any(item["cases"].keys() != cases.keys() for item in reports):
        parser.error("choose reports with the same cases")
    names = [n for n in cases if not args.group or n.startswith(args.group + "/")]
    if not names:
        parser.error("no cases match the requested group")
    labels = run_labels(reports)
    if args.throughput or args.latency:
        if args.throughput and reports[0]["settings"]["only"] == "stages":
            parser.error("prepared stage inputs have no JSON byte throughput, use --latency")
        unit = "µs/document" if args.latency else "Input MB/s"
        for report, label in zip(reports, labels):
            print(f"{unit}, {label}")
            order = []
            for name in names:
                rows = report["cases"][name]["measurements"]
                if set(order) != set(rows):
                    order = list(cases[name]["measurements"])
                    if set(order) != set(rows):
                        order = list(rows)
                    print("case".ljust(25), *(f"{d:>10}" for d in order))
                values = (rows[d]["ns_doc"] / 1000 if args.latency else rows[d]["MB_s"]
                          for d in order)
                print(f"{name:25}", *(f"{v:10.1f}" for v in values))
        return
    for report in reports:
        for name in names:
            row = report["cases"][name]
            if not {args.engine, args.reference} <= row["measurements"].keys():
                parser.error("the requested pair must be available for every case")
    print(f"Throughput of {args.engine} relative to {args.reference}")
    print(f"{'case':22}", *(f"{label:>10}" for label in labels), "    pair min     median        max    wins    ≥10x")
    for name in names:
        rows = [comparison(item["cases"][name], args.engine, args.reference) for item in reports]
        ratios = [f"{ratio:.2f}x".rjust(max(10, len(label))) for label, (ratio, _) in zip(labels, rows)]
        pairs = [p for _, samples in rows for p in samples]
        wins = sum(p > 1 for p in pairs)
        hits = sum(p >= 10 for p in pairs)
        print(f"{name:22}", *ratios, f"{min(pairs):11.2f}x {median(pairs):9.2f}x"
              f" {max(pairs):9.2f}x {wins:3}/{len(pairs)} {hits:3}/{len(pairs)}")


if __name__ == "__main__":
    main()
