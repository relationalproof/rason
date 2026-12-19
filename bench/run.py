"""Measure the public APIs. All input, checking and printing are outside the timers."""

import argparse
from decimal import Decimal
import hashlib
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RASON = ROOT / "bazel-bin/bench/rason_bench"
SERDE = ROOT / "build/serde/release/serde-bench"
GO = ROOT / "build/go-bench"
CONTROL = ROOT / "build/byte-control"
TYPED = {"rason": (RASON, "bytes"), "serde": (SERDE, "bytes"), "go": (GO, "bytes"),
         "scalar": (RASON, "scalar"), "rust_simd": (CONTROL, "bytes")}


def encode(value, ascii_only=False):
    return json.dumps(value, ensure_ascii=ascii_only, separators=(",", ":")).encode()


def trees(seed, *, padded=True):
    rng = random.Random(seed)
    names = ["alice", "林", "camille", "друг", "café"]
    rows = [dict(id=i, name=rng.choice(names), active=i % 3 != 0, tags=["red", "blue"],
                 scores=[i, -i, i / 8], note=None) for i in range(3000)]
    yield "small", encode(rows[1])
    if padded:
        for size in (4096, 16384):
            yield f"padded-{size}", encode(rows[1]).ljust(size, b" ")
    yield "records", encode(rows)
    yield "numbers", encode([rng.randrange(-10000000, 10000000) / 16 for _ in range(30000)])
    yield "text", encode(["A long string of text with 中文 and café. " * 8 + str(i)
                          for i in range(1000)])
    yield "escapes", encode(['line\n"quote"\t\\你好 🚀 ' * 4 + str(i) for i in range(2000)], True)
    yield "nested", json.dumps([{"a": [{"b": [i, {}, False]}, None]} for i in range(2000)],
                                indent=2).encode()
    yield "bazel-lock", (ROOT / "MODULE.bazel.lock").read_bytes()
    yield "digits", digits(random.Random(seed), 65536)[0]


def digits(rng, count):
    # Avoid a temporary list of millions of Python objects for the large case.
    values = rng.randbytes(count).translate(bytes(x % 10 for x in range(256)))
    result = bytearray(count * 2 + 1)
    result[0] = 91
    result[1::2] = values.translate(bytes((x + 48) % 256 for x in range(256)))
    result[2::2] = b"," * count
    result[-1] = 93
    return bytes(result), values


def arrays(rng):
    yield "tiny", *digits(random.Random(0), 24)
    yield "digits", *digits(rng, 65536)
    yield "large", *digits(rng, 24 * 1024 * 1024)
    for name, limit in [("two-digit-mix", 100), ("mixed", 256), ("spaced", 10)]:
        values = [rng.randrange(limit) for _ in range(65536)]
        text = json.dumps(values).encode() if name == "spaced" else encode(values)
        yield name, text, bytes(values)


def invoke(driver, data, count=0):
    binary, mode = driver
    return subprocess.check_output([binary, mode, str(count)], input=data, timeout=90)


def differential(seed):
    rng = random.Random(seed)
    for n in [0, 1, 31, 32, 33, 63, 64, 65, 257, 4097]:
        for limit in [10, 256]:
            values = [rng.randrange(limit) for _ in range(n)]
            for driver in TYPED.values():
                if invoke(driver, encode(values)) != bytes(values):
                    raise ValueError((driver, n, limit))
    text, _ = digits(rng, 65)
    for i in range(1, 129):
        invalid = text[:i] + b"/" + text[i + 1:]
        for binary, mode in TYPED.values():
            proc = subprocess.run([binary, mode, "0"], input=invalid, capture_output=True, timeout=5)
            if proc.returncode != 1 or proc.stdout:
                raise ValueError((binary, mode, i, proc.returncode))
    print("Byte arrays: 20 valid inputs and 128 damaged positions passed on all five paths.", flush=True)


def measure(drivers, data, expected, rounds, ms, *, normalize=None, sample=invoke, reference="serde"):
    results = {}
    for name, driver in drivers.items():
        output = invoke(driver, data)
        if isinstance(expected, bytes):
            correct = output == expected
        else:
            correct = (normalize or canonical)(output) == expected["canonical"]
        if not correct:
            raise ValueError(f"{name} disagrees with the expected output")
        count = 1
        while True:
            elapsed = int(invoke(driver, data, count))
            if elapsed >= ms * 100_000:
                break
            count *= 4
        count = max(1, math.ceil(count * ms * 1_000_000 / elapsed))
        results[name] = {"iterations": count, "ns": []}
    order = list(drivers)
    for _ in range(rounds):
        for name in order:
            row = results[name]
            row["ns"].append(int(sample(drivers[name], data, row["iterations"])))
        order = order[1:] + order[:1]
    for row in results.values():
        row["ns_doc"] = statistics.median(row["ns"]) / row["iterations"]
        row["MB_s"] = len(data) * 1000 / row["ns_doc"]
    ratios = [(s / results[reference]["iterations"]) / (r / results["rason"]["iterations"])
              for s, r in zip(results[reference]["ns"], results["rason"]["ns"])]
    return {"input_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "measurements": results, "paired_speedups": ratios,
            "speedup": results[reference]["ns_doc"] / results["rason"]["ns_doc"]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    p.add_argument("--rounds", type=int, default=8)
    p.add_argument("--ms", type=int, default=120)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--only", choices=["bytes", "parse", "write"])
    p.add_argument("--out", type=Path, default=ROOT / "build/results.json")
    args = p.parse_args()
    if args.rounds < 1 or args.ms < 1:
        p.error("rounds and ms must be positive")
    os.sched_setaffinity(0, {args.cpu})
    report = {"settings": {k: v for k, v in vars(args).items() if k != "out"}, "cases": {}}
    differential(args.seed)
    print("Median input MB/s          Rason     serde     ratio        Go    scalar  Rust SIMD")
    for mode in [args.only] if args.only else ["bytes", "parse", "write"]:
        rng = random.Random(args.seed)
        if mode == "bytes":
            drivers = TYPED
            fixtures = arrays(rng)
        else:
            drivers = {"rason": (RASON, mode), "serde": (SERDE, mode), "go": (GO, mode)}
            fixtures = ((label, data, {"canonical": canonical(data)}) for label, data in trees(args.seed, padded=mode == "parse"))
        for label, data, expected in fixtures:
            name = f"{mode}/{label}"
            case = measure(drivers, data, expected, args.rounds, args.ms)
            rows = case["measurements"]
            control = ""
            if mode == "bytes":
                control = f"{rows['scalar']['MB_s']:10.1f}{rows['rust_simd']['MB_s']:11.1f}"
            print(f"{name:22}{rows['rason']['MB_s']:10.1f}{rows['serde']['MB_s']:10.1f}"
                  f"{case['speedup']:9.2f}x{rows['go']['MB_s']:10.1f}{control}", flush=True)
            report["cases"][name] = case
    if not args.only:
        digests = {report["cases"][f"{mode}/digits"]["sha256"] for mode in ("bytes", "parse", "write")}
        if len(digests) != 1:
            raise ValueError("typed and dynamic digit inputs differ")
    args.out.write_text(json.dumps(report, indent=2) + "\n")


def canonical(data):
    # Go marshals integral floats without ".0". Compare exact numerical
    # values, tagging them so that Python cannot equate true with 1.
    def number(token):
        return ("number", Decimal(token))

    return json.loads(data, parse_int=number, parse_float=number)


if __name__ == "__main__":
    main()
