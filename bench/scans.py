"""Compare two Rason revisions, preserving number tokens on identical inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import random

import polygon
from common import corpus
from documents import documents
from load_guard import LoadGuard
from run import ROOT, RASON, encode, invoke, measure, trees


def inputs(seed):
    yield from corpus()
    for name, data in trees(seed):
        if name in {"records", "numbers", "digits", "nested", "padded-16384"}:
            yield name, data
    # Keep the amount of fractional data constant as tokens get longer.
    rng = random.Random(seed)
    digits = rng.randbytes(262144).translate(bytes(48 + i % 10 for i in range(256)))
    for n in (16, 64, 256, 1024, 4096):
        yield f"fraction-{n}", b"[0." + b",0.".join(
            digits[i:i + n] for i in range(0, len(digits), n)) + b"]"
    yield "mixed-padding", b"[" + b"\r\n\t " * 65536 + b"1]"
    value = list(range(4096))
    for _ in range(64):
        value = [value]
    yield "deep-tabs", json.dumps(value, indent="\t").encode()


def decimal_inputs(seed):
    yield from inputs(seed)
    # Use identical digit runs in each position and vary only the grammar
    # around them. Cover the first and second SIMD boundaries.
    rng = random.Random(seed)
    for width in (2, 15, 32, 33, 65):
        digits = rng.randbytes(width * 2048).translate(bytes(49 + i % 9 for i in range(256)))
        runs = [digits[i:i + width] for i in range(0, len(digits), width)]
        for name, prefix in (("integer", b"-"), ("decimal", b"-23."), ("exponent", b"1E-")):
            yield f"{name}-{width}", b"[" + b",".join(prefix + run for run in runs) + b"]"


def string_inputs(seed):
    yield from corpus()
    yield next(documents())  # Git Tree as a full document, with no typed decoder.
    for name, data in trees(seed, padded=False):
        if name in {"records", "text", "escapes"}:
            yield name, data
    # Keep total payload near 256 KiB while varying string length.
    rng = random.Random(seed)
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    payload = "".join(rng.choices(alphabet, k=262144))
    for n in (4, 12, 32, 128, 4096):
        yield f"ascii-{n}", encode([payload[i:i+n] for i in range(0, len(payload)-n+1, n)])
    for n in (4, 128, 1024):
        yield f"utf8-{7*n}", encode(["水🌍" * n] * (262144 // (7*n)))


def unicode_inputs(seed):
    yield from string_inputs(seed)
    for name, phrase in [
        ("latin", "àéîñß"), ("cjk", "在臺北吃小籠包。"), ("hangul", "한국어 처리 속도"),
        ("emoji", "🌏🫖🍀🚀"), ("mixed", "Rattle 自動驗證 1 → 2 🚀!"),
    ]:
        # Cut only between phrases. Labels give the actual UTF-8 byte lengths.
        for target in (1024, 8192):
            text = phrase * (target // len(phrase.encode()))
            size = len(text.encode())
            yield f"{name}-{size}", encode([text] * (262144 // size))
    yield "ascii-8192", encode(["ordinary English" * 512] * 32)


def fused_inputs(seed):
    yield from unicode_inputs(seed)
    # Keep both payload length and character counts fixed within each pair.
    # Only the position of the non-ASCII scalar changes.
    for size in (128, 1024, 8192):
        ascii_text = "x" * (size - 3)
        count = 262144 // size
        yield f"early-{size}", encode(["水" + ascii_text] * count)
        yield f"late-{size}", encode([ascii_text + "水"] * count)


def structure_inputs(seed):
    yield from corpus()
    yield next(documents())
    for name, data in trees(seed):
        if name != "padded-4096":
            yield name, data
    # Preserve the tokens and vary only JSON whitespace.
    rows = [{"id": i, "flags": [True, False, None], "data": {"name": "水", "empty": []}}
            for i in range(2000)]
    yield "layout-compact", encode(rows)
    for label, indent in [("spaces", "    "), ("tabs", "\t"), ("mixed", " \t ")]:
        yield "layout-" + label, json.dumps(rows, ensure_ascii=False, indent=indent).encode()
    yield "flat-scalars", encode([None, False, True, 1, -1, "a"] * 8192)
    yield "empty-containers", encode([{}, []] * 8192)
    yield "deep", b'[{"a":' * 63 + b'0' + b'}]' * 63
    yield "mixed-padding", b"[" + b"\r\n\t " * 65536 + b"1]"


def array_inputs(seed):
    yield from structure_inputs(seed)
    # Keep the same numeric spellings in the same order at every width.
    rng = random.Random(seed)
    numbers = [f"{rng.randrange(-999, 1000)}.{rng.randrange(10**12):012d}".encode()
               for _ in range(16384)]
    for width in (1, 2, 3, 4, 8, 32, 1024):
        rows = [b"[" + b",".join(numbers[i:i + width]) + b"]"
                for i in range(0, len(numbers), width)]
        yield f"rows-{width}", b"[" + b",".join(rows) + b"]"
    yield "flat-decimals", b"[" + b",".join(numbers) + b"]"
    yield "spaced-decimals", b"[" + b" , ".join(numbers) + b"]"
    yield "alternating", b"[" + b",".join(x + b",null" for x in numbers) + b"]"


def float_inputs(seed):
    for name, data in corpus():
        if name.endswith("-canada"):
            yield name, data
    # The three decimal forms give identical binary64 values. Use the same
    # polygon shape for integers, short fractions and two fallback controls.
    rng = random.Random(seed)
    coefficients = [rng.randrange(-90_000_000, 90_000_000) for _ in range(16384)]
    fixed = [f"{n / 1e6:.6f}" for n in coefficients]
    for name, values in [
        ("integer", list(map(str, coefficients))),
        ("fixed", fixed),
        ("exponent", [f"{n}e-6" for n in coefficients]),
        ("long", [x + "0" * 32 for x in fixed]),
    ]:
        yield name, polygon_bytes(values)


def polygon_bytes(values):
    if len(values) % 2:
        raise ValueError("coordinates must come in pairs")
    points = (f"[{x},{y}]" for x, y in zip(values[::2], values[1::2]))
    return (b'{"features":[{"geometry":{"coordinates":[['
            + ",".join(points).encode("ascii") + b']]}}]}')


def pairform_inputs(seed):
    # All forms have identical output bits. Two redundant zeros make
    # the fixed token exactly as long as an integer followed by "e-6".
    rng = random.Random(seed)
    fixed, exponent = [], []
    for _ in range(8192):
        digits = str(rng.randrange(10_000_000, 99_999_999))
        sign = rng.choice(("", "-"))
        fixed.append(sign + digits[:2] + "." + digits[2:] + "00")
        exponent.append(sign + digits + "e-6")
    for name, alternate in (
        ("exponent", exponent),
        ("space", [" " + x for x in fixed]),
        ("long", [x + "0" * 32 for x in fixed]),
    ):
        for side in (0, 1):
            tokens = fixed.copy()
            tokens[side::2] = alternate[side::2]
            yield f"pair-{name}-{side}", polygon_bytes(tokens)
    yield "pair-fixed", polygon_bytes(fixed)
    yield "pair-exponents", polygon_bytes(exponent)
    yield "pair-mixed", polygon_bytes([rng.choice(pair) for pair in zip(fixed, exponent)])


def fraction_inputs(seed, *, tails=False):
    yield from float_inputs(seed)
    # Move through the first and second eight-digit boundaries, keeping
    # signs, integer parts, leading fractional digits and pair order fixed.
    rng = random.Random(seed)
    values = [f"{rng.randrange(-90, 91)}.{rng.randrange(10**17):017d}" for _ in range(16384)]
    widths = (7, 8, 9, 12, 15, 16, 17)
    for width in range(1, 18) if tails else widths:
        yield f"width-{width}", polygon_bytes([v[:len(v) - 17 + width] for v in values])
    yield "mixed", polygon_bytes([v[:len(v) - 17 + rng.choice(widths)] for v in values])
    if tails:
        yield "mixed-all", polygon_bytes([v[:len(v) - 17 + rng.randint(1, 17)] for v in values])


def precision_inputs(seed):
    # An extra sign moves the delimiter across a SIMD boundary at 29
    # and 61 places. Keep the first 30 digits of earlier fixtures.
    rng = random.Random(seed)
    digits = [f"{rng.randrange(10**30):030d}" for _ in range(16384)]
    digits = [x + f"{rng.randrange(10**32):032d}" for x in digits]
    for width in (17, 18, 19, 20, 24, 28, 29, 30, 60, 61, 62):
        values = ["0." + x[:width] for x in digits]
        yield f"positive-{width}", polygon_bytes(values)
        yield f"negative-{width}", polygon_bytes(["-" + x for x in values])
        yield f"signed-{width}", polygon_bytes([("-" if i % 2 else "") + x for i, x in enumerate(values)])


def sign_inputs(seed):
    # Move only the minus signs. All three schedules give exactly half
    # the components a minus sign and have the same total byte count.
    rng = random.Random(seed)
    count = 16384
    digits = [f"{rng.randrange(10**20):020d}" for _ in range(count)]
    grouped = [""] * (count // 2) + ["-"] * (count // 2)
    shuffled = grouped.copy()
    rng.shuffle(shuffled)
    for width in (1, 6, 8, 15, 19, 20):
        values = ["0." + x[:width] for x in digits]
        for order, signs in (("grouped", grouped), ("alternating", ["", "-"] * (count // 2)),
                             ("shuffled", shuffled)):
            yield f"{order}-{width}", polygon_bytes([s + x for s, x in zip(signs, values, strict=True)])


def integer_inputs(seed):
    # The result is binary64 even for inputs spelled without a point.
    # Above i64::MAX use positive magnitudes so every input is in the
    # common signed or unsigned integer domain of the peer libraries.
    rng = random.Random(seed)
    limit = 1 << 53
    ranges = [
        ("digits-15", 10**14, 10**15),
        ("exact-16", 10**15, limit + 1),
        ("large-16", limit + 1, 10**16),
        ("digits-17", 10**16, 10**17),
        ("digits-18", 10**17, 10**18),
        ("signed-19", 10**18, 1 << 63),
        ("unsigned-19", 1 << 63, 10**19),
        ("digits-20", 10**19, 1 << 64),
    ]
    for name, start, end in ranges:
        values = [start, end - 1] + [rng.randrange(start, end) for _ in range(8190)]
        if start < 1 << 63:
            values[1::2] = [-n for n in values[1::2]]
        yield name, polygon_bytes(list(map(str, values)))
    # Interleave the two sides of the exact-integer limit, including ties.
    values = [limit + rng.randrange(-4096, 4096) for _ in range(8192)]
    yield "near-53", polygon_bytes([str(-n if i % 2 else n) for i, n in enumerate(values)])


def coefficient_inputs(seed):
    # Moving the point preserves the 16 significant digits. Only the
    # number of fractional places and the order of the two paths vary.
    rng = random.Random(seed)
    limit = 1 << 53
    distances = [0, 1, 2, 3] + [rng.randrange(10**14) for _ in range(8188)]
    low = [str(limit - n) for n in distances]
    high = [str(limit + n + 1) for n in distances]
    grouped = low[::2] + high[::2]
    shuffled = grouped.copy()
    rng.shuffle(shuffled)
    for width in (8, 9, 12, 14, 15, 16):
        for order, digits in (("low", low), ("high", high), ("grouped", grouped), ("shuffled", shuffled)):
            values = [(x[:-width] or "0") + "." + x[-width:] for x in digits]
            yield f"{order}-{width}", polygon_bytes(values)


def midpoint_inputs(seed):
    # Use adjacent binary64 values in [64, 100). Their spacing is 2^-46.
    # The two closest 17-place decimals straddle the exact midpoint.
    # Moving each 355 decimal units away stays inside the same rounding
    # bin (half the spacing is over 710 units). Keep the outputs fixed.
    rng = random.Random(seed)
    scale = 10**17
    boundaries = [rng.randrange(64 << 46, (100 << 46) - 1) for _ in range(2048)]
    below = [(2 * n + 1) * scale // (1 << 47) for n in boundaries]
    mixed = [False, True] * (len(below) // 2)
    rng.shuffle(mixed)
    for label, near in [
        ("far", [False] * len(below)),
        ("near", [True] * len(below)),
        ("grouped", sorted(mixed)),
        ("alternating", [False, True] * (len(below) // 2)),
        ("shuffled", mixed),
    ]:
        values = []
        for q, close in zip(below, near, strict=True):
            offset = 0 if close else 355
            for c in (q - offset, q + 1 + offset):
                values.append(f"{c // scale}.{c % scale:017d}")
        yield f"midpoint-{label}", polygon_bytes(values)


def width_inputs(seed):
    # Repeat the same values in the second half, swapping the spelling
    # of each one. Only the placement of redundant zeros changes.
    rng = random.Random(seed)
    rows = [rng.choice(("", "-")) + str(rng.randrange(10, 90)) + "." + f"{rng.randrange(10**16):016d}"
            for _ in range(2048)]
    grouped = [False] * len(rows)
    alternating = [False, True] * (len(rows) // 2)
    shuffled = alternating.copy()
    rng.shuffle(shuffled)
    for width in (1, 7, 8, 9, 10, 14, 16):
        values = [x[:x.index(".") + 1 + width] for x in rows]
        for order, flags in (("grouped", grouped), ("alternating", alternating), ("shuffled", shuffled)):
            first = [x + "0" if pad else x for x, pad in zip(values, flags, strict=True)]
            second = [x if pad else x + "0" for x, pad in zip(values, flags, strict=True)]
            yield f"widths-{order}-{width}", polygon_bytes(first + second)


def blend_inputs(seed):
    # Use the same signs and digits with and without a decimal point.
    # Shuffle only the choice of token kind, preserving order within each.
    rng = random.Random(seed)
    rows = [(rng.choice(("", "-")), str(rng.randrange(10**17, 10**18))) for _ in range(4096)]
    grouped = [0] * len(rows) + [1] * len(rows)
    shuffled = grouped.copy()
    rng.shuffle(shuffled)
    for width in (8, 11, 16, 18):
        integers = [sign + digits[:width] for sign, digits in rows]
        decimals = [sign + digits[:2] + "." + digits[2:width] for sign, digits in rows]
        for label, order in (("grouped", grouped), ("alternating", [0, 1] * len(rows)), ("shuffled", shuffled)):
            streams = (iter(integers), iter(decimals))
            yield f"blend-{label}-{width}", polygon_bytes([next(streams[k]) for k in order])


def compact_inputs(seed):
    # Use prefixes of the same signed magnitudes at every width. The
    # decimal cases hold total digits constant while moving the point.
    rng = random.Random(seed)
    rows = [(rng.choice(("", "-")), str(rng.randrange(10**13, 10**14))) for _ in range(8192)]
    varying = []
    for width in range(1, 15):
        values = [sign + digits[:width] for sign, digits in rows]
        yield f"int-{width}", polygon_bytes(values)
        varying.extend(values[:512])
    yield "int-grouped", polygon_bytes(varying)
    rng.shuffle(varying)
    yield "int-shuffled", polygon_bytes(varying)
    for whole in range(1, 9):
        values = [sign + digits[:whole] + "." + digits[whole:9] for sign, digits in rows]
        yield f"point-{whole}", polygon_bytes(values)


def cutoff_inputs(seed):
    # The first coefficient routed to the other path at each cutoff.
    # Reuse the distances and permutation across both limits and all scales.
    rng = random.Random(seed)
    offsets = [0, 1, 2, 3] + [rng.randrange(10**13) for _ in range(4092)]
    offsets = [-1 - n for n in offsets] + offsets
    shuffled = offsets.copy()
    rng.shuffle(shuffled)
    for label, first in (("decimal", 10**15), ("binary", (1 << 53) + 1)):
        for width in (1, 8, 9, 12, 13, 14, 15):
            for order, deltas in (("grouped", offsets), ("shuffled", shuffled)):
                digits = (str(first + delta) for delta in deltas)
                values = [(x[:-width] or "0") + "." + x[-width:] for x in digits]
                yield f"{label}-{order}-{width}", polygon_bytes(values)


def sticky_inputs(seed):
    # Keep all integer parts and signs fixed within each triplet.
    # The first two pairs include ties of both parities and the upper limit.
    rng = random.Random(seed)
    values = [1000000000000000064, 1000000000000000192, 9223372036854776832, 10**19 - 1]
    values.extend(rng.randrange(10**18, 10**19) for _ in range(8188))
    heads = [str(-n if i % 2 else n) + "." for i, n in enumerate(values)]
    for width in (2, 12, 33, 65, 256, 2048):
        zeros = "0" * width
        count = min(len(heads), 2 * (131072 // width))
        for label, tail in (("zero", zeros), ("early", "1" + zeros[1:]), ("late", zeros[:-1] + "1")):
            yield f"sticky-{label}-{width}", polygon_bytes([head + tail for head in heads[:count]])


def scale_inputs(seed):
    yield from split_inputs(seed)
    yield from boundary_inputs(seed)


def split_inputs(seed):
    # Move only the decimal point through the same 19 significant digits.
    # Both sides of 3 and 11 integer digits matter for eight-lane blocks.
    rng = random.Random(seed)
    digits = [str(10**18), str(10**19 - 1)]
    digits.extend(str(rng.randrange(10**18, 10**19)) for _ in range(8190))
    splits = [rng.randrange(1, 19) for _ in digits]
    for width in (*range(1, 19), None):
        values = []
        for i, text in enumerate(digits):
            point = width or splits[i]
            values.append(("-" if i % 2 else "") + text[:point] + "." + text[point:])
        yield f"whole-{width or 'mixed'}", polygon_bytes(values)


def boundary_inputs(seed):
    # One digit beyond the retained prefix. Positive and negative
    # tokens must differ only by the sign, including the mixed splits.
    rng = random.Random(seed)
    digits = [str(n) for n in (10**19, (1 << 64) - 1, 1 << 64, 10**20 - 1)]
    digits.extend(str(rng.randrange(10**19, 10**20)) for _ in range(8188))
    splits = [rng.randrange(1, 20) for _ in digits]
    for width in (1, 4, 11, 18, 19, None):
        values = []
        for text, split in zip(digits, splits, strict=True):
            point = width or split
            values.append(text[:point] + "." + text[point:])
        label = f"digits20-{width or 'mixed'}"
        yield label + "-positive", polygon_bytes(values)
        yield label + "-negative", polygon_bytes(["-" + x for x in values])
        yield label + "-alternating", polygon_bytes([("-" if i % 2 else "") + x for i, x in enumerate(values)])


def suffix_inputs(seed):
    # The fraction scanner keeps 19 places on these subunit numbers.
    # Straddle two 32-byte steps and the previous 64-byte token limit.
    rng = random.Random(seed)
    digits = [""] * 8192
    for width in (20, 30, 50, 51, 52, 60, 61, 62, 63, 82, 83, 84, 128, 256, 512, 1024, 2048):
        count = min(len(digits), 2 * (262144 // width))
        extra = width - len(digits[0])
        limit = 10 ** extra
        digits = [x + f"{rng.randrange(limit):0{extra}d}" for x in digits[:count]]
        values = [("-0." if i % 2 else "0.") + x for i, x in enumerate(digits)]
        yield f"dense-{width}", polygon_bytes(values)


# These generated documents are shared by revision and peer comparisons.
PEER_POLYGONS = {
    "pairforms": (pairform_inputs, "move exponents, spaces and long fractions between coordinate positions"),
    "midpoints": (midpoint_inputs, "vary proximity to binary64 midpoints with identical rounded coordinates"),
    "widths": (width_inputs, "move redundant fractional zeros without changing decoded values"),
    "blends": (blend_inputs, "vary integer and fraction order at a fixed coefficient width"),
    "compact": (compact_inputs, "sweep short integers and move the point within nine-digit coefficients"),
    "cutoffs": (cutoff_inputs, "group or shuffle coefficients across the decimal and binary conversion limits"),
    "scale": (scale_inputs, "move the decimal point through signed 19- and 20-digit coefficients"),
    "integers": (integer_inputs, "decode 15 to 20 decimal digits to binary64 across integer boundaries"),
    "suffixes": (suffix_inputs, "vary dense fractional suffixes across SIMD boundaries up to 2048 places"),
}


def add_peer_polygons(group):
    for name, (_, description) in PEER_POLYGONS.items():
        group.add_argument("--" + name, dest="suite", action="store_const", const=name, help=description)


POLYGON_SUITES = {
    **{name: generate for name, (generate, _) in PEER_POLYGONS.items()},
    "floats": float_inputs,
    "fractions": fraction_inputs,
    "tails": lambda seed: fraction_inputs(seed, tails=True),
    "precision": precision_inputs,
    "signs": sign_inputs,
    "coefficients": coefficient_inputs,
    "sticky": sticky_inputs,
}


def add_polygon_suites(fixtures):
    add_peer_polygons(fixtures)
    fixtures.add_argument("--floats", dest="suite", action="store_const", const="floats",
                          help="compare direct binary64 extraction with bitwise output checks")
    fixtures.add_argument("--fractions", dest="suite", action="store_const", const="fractions",
                          help="add uniform and mixed widths around eight-digit boundaries")
    fixtures.add_argument("--tails", dest="suite", action="store_const", const="tails",
                          help="include every fractional width from one to seventeen and a mixture of all widths")
    fixtures.add_argument("--precision", dest="suite", action="store_const", const="precision",
                          help="compare signs on the same fractions at the coefficient and lookahead limits")
    fixtures.add_argument("--sticky", dest="suite", action="store_const", const="sticky",
                          help="move the only nonzero fractional digit after 19 whole digits")
    fixtures.add_argument("--coefficients", dest="suite", action="store_const", const="coefficients",
                          help="vary decimal scale and order across the exact integer limit of binary64")
    fixtures.add_argument("--signs", dest="suite", action="store_const", const="signs",
                          help="vary sign order at fixed magnitudes, widths and byte counts")


def cases(seed, *, suite="numbers"):
    if suite in POLYGON_SUITES:
        for name, data in POLYGON_SUITES[suite](seed):
            yield "polygon/" + name, data
        return
    source = {
        "numbers": inputs,
        "strings": string_inputs,
        "utf8": unicode_inputs,
        "fused": fused_inputs,
        "structure": structure_inputs,
        "decimals": decimal_inputs,
        "arrays": array_inputs,
    }[suite]
    for mode in ("document", "parse"):
        for name, data in source(seed):
            yield mode + "/" + name, data


def tokens(data):
    def number(spelling):
        return ("number", spelling)

    return json.loads(data, parse_int=number, parse_float=number)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--candidate", type=Path, default=RASON, help="use a saved candidate executable")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--cycles", type=int, default=6, help="pairs of alternating rounds")
    parser.add_argument("--ms", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    fixtures = parser.add_mutually_exclusive_group()
    fixtures.add_argument("--strings", dest="suite", action="store_const", const="strings",
                          help="use the string scanner fixtures")
    fixtures.add_argument("--utf8", dest="suite", action="store_const", const="utf8",
                          help="include long strings from multiple scripts")
    fixtures.add_argument("--fused", dest="suite", action="store_const", const="fused",
                          help="include equal-length strings with early and late UTF-8")
    fixtures.add_argument("--structure", dest="suite", action="store_const", const="structure",
                          help="compare container loops and whitespace layouts")
    fixtures.add_argument("--decimals", dest="suite", action="store_const", const="decimals",
                          help="vary digit run lengths in integers, fractions and exponents")
    fixtures.add_argument("--arrays", dest="suite", action="store_const", const="arrays",
                          help="vary row width, spacing and transitions between numbers and nulls")
    add_polygon_suites(fixtures)
    parser.set_defaults(suite="numbers")
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--max-busy", type=int)
    parser.add_argument("--busy-timeout", type=int, default=300, metavar="SECONDS",
                        help="time limit for retrying a sample with --max-busy (default 300)")
    parser.add_argument("--out", type=Path, default=ROOT / "build/scans.json")
    args = parser.parse_args()
    if min(args.cycles, args.ms) < 1:
        parser.error("cycles and ms must be positive")
    if args.max_busy is not None and args.max_busy < 2:
        parser.error("max-busy should allow for the benchmark CPU")
    if args.busy_timeout < 1:
        parser.error("busy-timeout must be positive")
    guard = LoadGuard(args.max_busy, timeout=args.busy_timeout) if args.max_busy else None
    os.sched_setaffinity(0, {args.cpu})
    paths = {"before": args.before.resolve(), "rason": args.candidate.resolve()}
    if args.reverse:
        paths = dict(reversed(list(paths.items())))
    settings = dict(only="scans", seed=args.seed, cpu=args.cpu, rounds=args.cycles * 2,
                    ms=args.ms, suite=args.suite, reverse=args.reverse, max_busy=args.max_busy,
                    binary_sha256={k: hashlib.sha256(p.read_bytes()).hexdigest()
                                   for k, p in paths.items()})
    if guard:
        settings["min_child_share"] = guard.min_share
        settings["busy_timeout"] = guard.timeout
    report = {"settings": settings, "cases": {}}
    print("Input MB/s".ljust(26), "   before    rason    ratio")
    for label, data in cases(args.seed, suite=args.suite):
        mode = label.split("/")[0]
        group = {k: (p, mode) for k, p in paths.items()}
        if mode == "polygon":
            expected = polygon.reference(data)
        else:
            expected = invoke(group["before"], data)
            if tokens(expected) != tokens(data):
                raise ValueError(f"{label} baseline changed the input value or number spelling")
        retries = guard.retries if guard else 0
        result = measure(group, data, expected, settings["rounds"], args.ms,
                         reference="before", sample=guard or invoke)
        if guard:
            result["load_retries"] = guard.retries - retries
        if mode == "polygon":
            result.update(polygon.metadata(expected))
        report["cases"][label] = result
        rows = result["measurements"]
        print(f"{label:26} {rows['before']['MB_s']:9.1f} {rows['rason']['MB_s']:8.1f}"
              f" {result['speedup']:7.2f}x", flush=True)
    for name, path in paths.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != settings["binary_sha256"][name]:
            raise ValueError(f"{name} executable changed during the run")
    args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
