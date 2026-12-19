"""Fetch only pinned JSON fixtures. Cache verified bytes in the ignored build directory."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
from urllib.request import urlopen

from run import GO, RASON, ROOT, SERDE, canonical, measure, trees

REV = "25783549e0da9d2a0e63ea8dc8d872b86a546726"
EXAMPLES = f"https://raw.githubusercontent.com/simdjson/simdjson/{REV}/jsonexamples"
SOURCES = {
    "github": (f"https://api.github.com/repos/simdjson/simdjson/git/trees/{REV}?recursive=1",
               "dfdadfad3ddc25ca66d23e2e9f5aaee3dcd27468e3dd2883ac3965fda8515437"),
    "twitter": (f"{EXAMPLES}/twitter.json",
                "30721e496a8d73cfc50658923c34eb2c0fbe15ee6835005e43ee624d8dedf200"),
    "citm_catalog": (f"{EXAMPLES}/citm_catalog.json",
                     "a73e7a883f6ea8de113dff59702975e60119b4b58d451d518a929f31c92e2059"),
}


def documents():
    cache = ROOT / "build/documents"
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCES.items():
        path = cache / f"{name}.json"
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(url, timeout=30) as response:
                data = response.read(2_000_000)
            if name == "github":
                # The API may vary whitespace by client. Reproduce the original
                # two-space HTTP response, including its trailing newline.
                data = (json.dumps(json.loads(data), indent=2) + "\n").encode()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"fixture mismatch for {name} from {url}")
        if not path.exists():
            path.write_bytes(data)
        yield name, data


def inputs(seed):
    yield from documents()
    for name, data in trees(seed, padded=False):
        yield name, data
    rng = random.Random(seed)
    leaves = [str(rng.randrange(10)).encode() for _ in range(1500)]
    # Hold the leaf values and the number of chains constant across depths.
    for kind, start, end in [("array", b"[", b"]"), ("object", b'{"child":', b"}")]:
        for depth in (1, 8, 32, 64):
            rows = [start * depth + leaf + end * depth for leaf in leaves]
            yield f"{kind}-{depth}", b"[" + b",".join(rows) + b"]"


def main():
    parser = argparse.ArgumentParser(description="Compare full owned and borrowed parsing.")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--ms", type=int, default=75)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--before", type=Path, help="Optional rason_bench from revision 19e6ef0")
    parser.add_argument("--out", type=Path, default=ROOT / "build/documents.json")
    args = parser.parse_args()
    if args.rounds < 1 or args.ms < 1:
        parser.error("rounds and ms must be positive")
    os.sched_setaffinity(0, {args.cpu})
    settings = dict(cpu=args.cpu, rounds=args.rounds, ms=args.ms, seed=args.seed, only="documents",
                    before=bool(args.before))
    report = {"settings": settings, "cases": {}}
    drivers = {"rason": (RASON, "parse"), "document": (RASON, "document"),
               "serde": (SERDE, "parse"), "go": (GO, "parse")}
    if args.before:
        drivers["before"] = (args.before.resolve(), "parse")
    print("MB/s".ljust(16), *(f"{d:>10}" for d in drivers), "    Value   Document")
    for name, data in inputs(args.seed):
        drivers["go"] = (GO, "exact" if name == "twitter" else "parse")
        case = measure(drivers, data, {"canonical": canonical(data)}, args.rounds, args.ms)
        report["cases"][name] = case
        rows = case["measurements"]
        print(f"{name:16}", *(f"{rows[d]['MB_s']:10.1f}" for d in drivers),
              f"{case['speedup']:8.2f}x {rows['serde']['ns_doc']/rows['document']['ns_doc']:9.2f}x",
              flush=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
