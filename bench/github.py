"""Check complete typed Git Tree outputs, then time equivalent ownership modes."""

import argparse
import copy
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
import random
import subprocess

from documents import documents
from run import GO, RASON, ROOT, SERDE, canonical, encode, invoke, measure


def layouts(seed):
    data = next(documents())[1]
    yield "original", data
    obj = json.loads(data)
    compact = encode(obj)
    yield "compact", compact
    rng = random.Random(seed)
    shuffled = copy.deepcopy(obj)
    for i, entry in enumerate(shuffled["tree"]):
        pairs = list(entry.items())
        rng.shuffle(pairs)
        shuffled["tree"][i] = dict(pairs)
    yield "shuffled", encode(shuffled)
    # Preserve decoded keys and values while requiring escape processing.
    escaped = compact.replace(b'"path":', br'"p\u0061th":')
    yield "escaped", escaped.replace(b"https:", br"htt\u0070s:")
    extended = copy.deepcopy(obj)
    for i, entry in enumerate(extended["tree"]):
        entry["extra"] = {"tags": [None, True, i], "note": 'snow "雪"'}
    yield "extended", encode(extended)


def expected(data):
    obj = json.loads(data)
    for entry in obj["tree"]:
        entry.setdefault("size", None)
        entry.pop("extra", None)
    return {"canonical": canonical(encode(obj))}


def drivers(mode, baseline=None, control=None):
    option = "github" if mode == "owned" else "github-borrow"
    result = {"rason": (RASON, option), "serde": (SERDE, option)}
    if mode == "owned":
        result["go"] = (GO, option)
    if baseline:
        result["before"] = (Path(baseline).resolve(), option)
    if control:
        result["control"] = (Path(control).resolve(), option)
    return result


def unsigned_cases():
    # Boundaries for decimal digit counts and binary integer widths.
    limit = 2**64
    edges = {base**i + k for base in (2, 10) for i in range(65)
             for k in (-1, 0, 1) if 0 <= base**i + k < limit}
    rng = random.Random(8259)
    return sorted(edges) + [rng.randrange(limit) for _ in range(4096)]


def repeated_headers(tree):
    # Repeat a prefix crossing a SIMD block, then vary only the gap after
    # the colon. The first entry populates the same slot as the second.
    item = tree["tree"][0]
    document = encode(dict(tree, tree=[item, dict(item, path="second")]))
    prefix = b'\r\n' + b' ' * 32 + b'"path"\t:'
    valid = document.replace(b'"path":', prefix).replace(b':"second"', b': \n"second"')
    start = valid.rindex(prefix)
    broken = [valid[:i] + b'\x00' + valid[i + 1:] for i in range(start, start + len(prefix))]
    return valid, broken


def check_schema(make_drivers=drivers):
    item = dict(path="雪", mode="0644", type="blob", sha="s", size=2**64 - 1, url="u")
    tree = dict(sha="s", url="u", tree=[item], truncated=False)
    invalid = [b"", encode(tree) + b" true", encode(tree)[:-1] + b",}",
               encode(tree).replace(b'"size":', b'"size":0,"size":'),
               encode(tree).replace(b'"path":', br'"p\u0061th":"","path":'),
               encode(tree)[:-1] + b',"unknown":[1,]}']
    for key in tree:
        invalid.append(encode({k: v for k, v in tree.items() if k != key}))
    for key in item:
        if key != "size":
            invalid.append(encode(dict(tree, tree=[{k: v for k, v in item.items() if k != key}])))
    for bad in [-1, 2**64, 0.5, "1", True]:
        invalid.append(encode(dict(tree, tree=[dict(item, size=bad)])))
    repeated, corrupt = repeated_headers(tree)
    invalid.extend(corrupt)
    # Exercise every relative field order, with and without the optional
    # size. Vary values and key spellings across consecutive cache lookups.
    rows = []
    for fields in (item, [k for k in item if k != "size"]):
        for order in permutations(fields):
            row = {k: item[k] for k in order}
            row["path"] = f"雪/{len(rows)}"
            raw = encode(row)
            if len(rows) % 3 == 0:
                raw = raw.replace(b'"path":', br'"p\u0061th":')
            rows.append(raw)
    data_orders = encode(dict(tree, tree=[])).replace(b'[]', b'[' + b','.join(rows) + b']')
    want = expected(data_orders)["canonical"]
    sizes = unsigned_cases()
    size_data = encode(dict(tree, tree=[dict(item, path=str(i), size=size)
                                        for i, size in enumerate(sizes)]))
    want_sizes = expected(size_data)["canonical"]
    for mode in ("owned", "borrowed"):
        group = make_drivers(mode)
        for driver in group.values():
            if canonical(invoke(driver, repeated)) != expected(repeated)["canonical"]:
                raise ValueError((driver, "repeated headers"))
            if canonical(invoke(driver, data_orders)) != want:
                raise ValueError((driver, "entry field permutations"))
            if canonical(invoke(driver, size_data)) != want_sizes:
                raise ValueError((driver, "unsigned integer conversion"))
            for size in [None, 0, 2**64 - 1]:
                data = encode(dict(tree, tree=[dict(item, size=size)]))
                if canonical(invoke(driver, data)) != expected(data)["canonical"]:
                    raise ValueError((driver, size))
        # Go permits missing fields and overwrites duplicates.
        for engine, (binary, option) in group.items():
            if engine == "go":
                continue
            for data in invalid:
                p = subprocess.run([binary, option, "0"], input=data, capture_output=True, timeout=5)
                if p.returncode != 1 or p.stdout:
                    raise ValueError((engine, mode, data[:160], p.returncode))
    print(f"All decoders matched {len(rows)} field orders and {len(sizes)} u64 values.")
    print(f"All non-Go drivers rejected {len(invalid)} invalid inputs in each ownership mode.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--ms", type=int, default=75)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--before", type=Path, help="Optional earlier rason_bench")
    parser.add_argument("--control", type=Path, help="Optional intermediate rason_bench")
    parser.add_argument("--out", type=Path, default=ROOT / "build/github.json")
    args = parser.parse_args()
    if min(args.rounds, args.ms) < 1:
        parser.error("rounds and ms must be positive")
    os.sched_setaffinity(0, {args.cpu})
    check_schema()
    settings = dict(cpu=args.cpu, rounds=args.rounds, ms=args.ms, seed=args.seed,
                    only="github", before=bool(args.before), control=bool(args.control))
    settings["binary_sha256"] = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, (path, _) in drivers("owned", args.before, args.control).items()
    }
    report = {"settings": settings, "cases": {}}
    for mode in ("owned", "borrowed"):
        group = drivers(mode, args.before, args.control)
        print("MB/s".ljust(20), *(f"{d:>10}" for d in group), "  vs serde")
        for name, data in layouts(args.seed):
            label = mode + "/" + name
            result = measure(group, data, expected(data), args.rounds, args.ms)
            report["cases"][label] = result
            rows = result["measurements"]
            print(f"{label:20}", *(f"{rows[d]['MB_s']:10.1f}" for d in group),
                  f"{result['speedup']:9.2f}x", flush=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
