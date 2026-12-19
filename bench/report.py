"""Rebuild inputs and audit sample arithmetic without using the benchmark binaries."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import median

from run import arrays, trees


def fixtures(settings):
    seed = settings["seed"]
    mode = settings["only"]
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
    for name, data in fixtures(settings):
        case = cases[name]
        if len(data) != case["input_bytes"] or hashlib.sha256(data).hexdigest() != case["sha256"]:
            raise ValueError(f"{name} input does not match this checkout")
        expected = {"rason", "serde", "go"}
        if name.startswith("bytes/"):
            expected.update(("scalar", "rust_simd"))
        if set(case["measurements"]) != expected:
            raise ValueError(f"{name} has different drivers")
        times = {}
        for engine, row in case["measurements"].items():
            samples = row["ns"]
            if len(samples) != settings["rounds"] or min(samples) <= 0 or row["iterations"] <= 0:
                raise ValueError(f"{name}/{engine} invalid samples")
            times[engine] = [sample / row["iterations"] for sample in samples]
            ns = median(times[engine])
            if not (math.isclose(ns, row["ns_doc"]) and math.isclose(len(data) * 1000 / ns, row["MB_s"])):
                raise ValueError(f"{name}/{engine} inconsistent timing or throughput")
        pairs = [s / r for s, r in zip(times["serde"], times["rason"])]
        ratio = median(times["serde"]) / median(times["rason"])
        if pairs != case["paired_speedups"] or not math.isclose(ratio, case["speedup"]):
            raise ValueError(f"{name} inconsistent ratios")
        checked.add(name)
    if checked != set(cases):
        raise ValueError("extra cases in report")
    if settings["only"] is None:
        hashes = {cases[mode + "/digits"]["sha256"] for mode in ("bytes", "parse", "write")}
        if len(hashes) != 1:
            raise ValueError("digit input mismatch between modes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    reports = [json.loads(path.read_text()) for path in args.reports]
    for report in reports:
        audit(report)
    cases = reports[0]["cases"]
    if any(item["cases"].keys() != cases.keys() for item in reports):
        parser.error("choose reports with the same cases")
    labels = [f"seed {item['settings']['seed']}" for item in reports]
    print(f"{'case':22}", *(f"{label:>10}" for label in labels), "    pair min     median        max   ≥10x")
    for name in cases:
        rows = [item["cases"][name] for item in reports]
        ratios = [f"{row['speedup']:9.2f}x" for row in rows]
        pairs = [p for row in rows for p in row["paired_speedups"]]
        hits = sum(p >= 10 for p in pairs)
        print(f"{name:22}", *ratios, f"{min(pairs):11.2f}x {median(pairs):9.2f}x"
              f" {max(pairs):9.2f}x {hits:3}/{len(pairs)}")


if __name__ == "__main__":
    main()
