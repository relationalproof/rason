"""Exercise both sides of exact binary64 ties using only integer arithmetic."""

import argparse
import json
import random
import struct
import subprocess

import polygon
from peers import coordinate_drivers
from run import RASON, invoke
from scans import (
    blend_inputs, coefficient_inputs, compact_inputs, cutoff_inputs, integer_inputs, midpoint_inputs,
    pairform_inputs, precision_inputs, scale_inputs, sign_inputs, sticky_inputs, suffix_inputs, width_inputs,
)


def neighbors(field, fraction):
    # For subnormals the leading bit is zero and the spacing equals that of
    # the first normal binade. The high neighbor may have a larger exponent.
    low = (field << 52) | fraction
    significand = fraction + ((1 << 52) if field else 0)
    power = max(field, 1) - 1023 - 52 - 2
    scale = 5 ** -power if power < 0 else 1 << power
    for quarter in (1, 2, 3):
        # Exact decimal for (significand + quarter/4) times the spacing.
        coefficient = (4 * significand + quarter) * scale
        text = f"{coefficient}e{min(power, 0)}"
        up = quarter == 3 or (quarter == 2 and low & 1)
        yield text, low + int(up)


def positions():
    for field in range(2047):
        # Both tie directions in every finite exponent. Include the first
        # subnormal, and cross into the next binade where it is finite.
        for fraction in (0, (1 << 52) - (1 if field < 2046 else 3)):
            for text, bits in neighbors(field, fraction):
                yield f"[{text},-{text}]", struct.pack("<QQ", bits, bits | (1 << 63))


def fixed_positions():
    # Move the point through all digit widths. Compute expected bits with
    # integer division on the exact rational, including ties to even.
    rng = random.Random(8259)
    for places in range(63):
        den = 10 ** places
        cases = {0, 1, 10 ** 19 - 1, 10 ** 19, 10 ** 19 + 1}
        # Check both ways that appending a fractional block can overflow.
        # Cross the sum limit, then the first prefix whose product is too large.
        if 1 <= places <= 16:
            factor = 10 ** (places if places <= 8 else places - 8)
            limit = 1 << 64
            cases.update((limit - 1, limit, limit + 1, (limit // factor + 1) * factor))
        # Above 2**53 a preliminary cast can introduce a second rounding.
        cases.update(range((1 << 53) - 4, (1 << 53) + 5))
        for width in range(1, 22):
            cases.update(rng.randrange(10 ** (width - 1), 10 ** width) for _ in range(64))
        # Long dense fractions exercise the scan beyond the retained digits.
        if places >= 30:
            cases.update(rng.randrange(10 ** places) for _ in range(512))
        for power in range(-60, 68):
            # Straddle a binade and the first two halfway points above it.
            for step in (0, 1, 3):
                center = (((1 << 53) + step) * den << max(power - 53, 0)) >> max(53 - power, 0)
                cases.update(range(max(0, center - 1), center + 3))
        for n in sorted(cases):
            yield fixed_pair(n, places)


def fixed_bits(n, places):
    # All nonzero ratios generated here are in the normal binary64 range.
    den = 10 ** places
    bits = 0
    if n:
        exponent = n.bit_length() - den.bit_length()
        if n << max(0, -exponent) < den << max(0, exponent):
            exponent -= 1
        divisor = den << max(0, exponent - 52)
        sig, rem = divmod(n << max(0, 52 - exponent), divisor)
        sig += 2 * rem > divisor or (2 * rem == divisor and sig & 1)
        bits = ((exponent + 1022) << 52) + sig
    return bits


def fixed_pair(n, places):
    digits = str(n).zfill(places + 1)
    text = digits[:-places] + "." + digits[-places:] if places else digits
    bits = fixed_bits(n, places)
    return f"[{text},-{text}]", struct.pack("<QQ", bits, bits | (1 << 63))


def compact_positions():
    # Cover every short whole part, including zero and the first values
    # needing a twentieth digit at 17 places. Keep both signs of zero.
    for places in range(1, 18):
        scale = 10**places
        for whole in range(1000):
            for fraction in (0, scale // 3, scale - 1):
                yield fixed_pair(whole * scale + fraction, places)


def integer_ties():
    # Probe either side of a midpoint, with both even and odd low bits.
    # Include the carry into each next binade and the first unsigned binade.
    for exponent in range(53, 64):
        step = 1 << (exponent - 52)
        for significand in (1 << 52, (1 << 52) + 1, (1 << 53) - 1):
            tie = significand * step + step // 2
            for delta in (-1, 0, 1):
                yield fixed_pair(tie + delta, 0)


def whole_midpoints():
    # All five binades intersecting [10^18, 10^19). Exercise both
    # tie directions and a carry across every internal power of two.
    for exponent in range(59, 64):
        step = 1 << (exponent - 52)
        first = max(10**18, 1 << exponent)
        limit = min(10**19, 1 << (exponent + 1))
        for lower in (first, first + step, limit - step):
            midpoint = lower + step // 2
            # Place the deciding digit on either side of the initial
            # lookahead and subsequent 32-byte fraction scan boundaries.
            for places in (1, 2, 10, 11, 12, 13, 32, 33, 34, 64, 65, 66, 2048):
                center = midpoint * 10**places
                for delta in (-1, 0, 1):
                    yield fixed_pair(center + delta, places)


def whole_residues():
    # Cover every discarded integer remainder for both parities of
    # the retained significand, including multiples of 64 away from ties.
    for exponent in range(59, 64):
        step = 1 << (exponent - 52)
        first = max(10**18, 1 << exponent)
        for whole in range(first, first + 2 * step):
            for fraction in (0, 1, 999):
                yield fixed_pair(whole * 1000 + fraction, 3)


def normalization_edges():
    # Move between normalization shifts, including the four-shift cutoff
    # at 2**59. The first discarded digit is either zero or nine.
    for power in range(59, 64):
        for places in range(19 if power == 59 else 1, 20):
            for delta in (-1, 0, 1):
                prefix = (1 << power) + delta
                for extra in (1, 33):
                    scale = 10 ** extra
                    for suffix in (0, scale - 1):
                        yield fixed_pair(prefix * scale + suffix, places + extra)


def midpoint_pairs(rng, places):
    # An odd 54-bit n times 2**-shift is an exact binary64 midpoint.
    # Keep both neighboring decimal coefficients below 10**19.
    den = 10 ** places
    for _ in range(12500):
        n = rng.randrange(1 << 53, 1 << 54) | 1
        shift = rng.randrange(max(0, den.bit_length() - 9), den.bit_length() + 53)
        below = n * den >> shift
        yield fixed_pair(below, places)
        yield fixed_pair(below + 1, places)


def distant_midpoints():
    # Half a binary64 step has denominator at most 2**1075, so scaling
    # by 10**2048 gives an exact integer even at the subnormal boundary.
    places = 2048
    fives = 5 ** places
    for field in (0, 1, 512, 990, 1020, 1022, 1023, 1024, 1075, 2046):
        # Include even and odd lower neighbors and a carry to the next binade.
        for fraction in (0, 1, (1 << 51) - 1, (1 << 52) - (2 if field == 2046 else 1)):
            low = (field << 52) | fraction
            significand = fraction + ((1 << 52) if field else 0)
            power = max(field, 1) - 1023 - 52 - 1
            midpoint = ((2 * significand + 1) * fives) << (places + power)
            for delta in (-1, 0, 1):
                digits = str(midpoint + delta).zfill(places + 1)
                text = digits[:-places] + "." + digits[-places:]
                bits = low + int(delta > 0 or (delta == 0 and low & 1))
                yield f"[{text},-{text}]", struct.pack("<QQ", bits, bits | (1 << 63))


def precision_reference(data):
    # Keep the spelling, including negative zero, until the integer oracle
    # has rounded the magnitude. Exponents in pairform_inputs are negative.
    def encode(text):
        decimal, _, shift = text.removeprefix("-").partition("e-")
        whole, _, fraction = decimal.partition(".")
        bits = fixed_bits(int(whole + fraction), len(fraction) + int(shift or 0))
        return struct.pack("<Q", bits | (int(text.startswith("-")) << 63))

    doc = json.loads(data, parse_int=encode, parse_float=encode)
    rings = doc["features"][0]["geometry"]["coordinates"]
    return b"".join(x for ring in rings for point in ring for x in point)


def check_precision(fixtures, *, peers=False):
    drivers = coordinate_drivers("polygon") if peers else {
        mode: (RASON, mode) for mode in ("coordinates", "polygon")
    }
    for seed in (42, 8259):
        count = 0
        for label, data in fixtures(seed):
            expected = precision_reference(data)
            if polygon.reference(data) != expected:
                raise ValueError(f"reference rounding mismatch for {label} at seed {seed}")
            for mode, driver in drivers.items():
                if invoke(driver, data) != expected:
                    raise ValueError(f"{mode} rounding mismatch for {label} at seed {seed}")
            count += len(expected) // 8
        print(f"{fixtures.__name__} at seed {seed} matched {count:,} components "
              f"across {len(drivers)} drivers and the timing reference.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peers", action="store_true", help="check typed drivers on generated polygons")
    parser.add_argument("--stress", action="store_true", help="check 1.5 million more signed decimals")
    args = parser.parse_args()
    check_positions(positions(), "signed quarter, halfway and three-quarter values")
    check_positions(integer_ties(), "signed integer midpoint neighbors")
    check_positions(whole_midpoints(), "signed midpoint neighbors with 19 whole digits")
    check_positions(whole_residues(), "signed values across all 19-digit integer remainders")
    check_positions(normalization_edges(), "signed suffixes across normalization shifts")
    check_positions(fixed_positions(), "signed fixed-point values")
    if args.stress:
        check_positions(compact_positions(), "signed decimals with up to three whole digits")
        check_positions(distant_midpoints(), "signed midpoint neighbors at scale 2048")
        check_precision(precision_inputs)
        check_precision(sign_inputs)
        check_precision(coefficient_inputs)
        check_precision(midpoint_inputs, peers=args.peers)
        check_precision(width_inputs, peers=args.peers)
        check_precision(pairform_inputs, peers=args.peers)
        check_precision(blend_inputs, peers=args.peers)
        check_precision(compact_inputs, peers=args.peers)
        check_precision(cutoff_inputs, peers=args.peers)
        check_precision(sticky_inputs)
        check_precision(scale_inputs, peers=args.peers)
        check_precision(integer_inputs, peers=args.peers)
        check_precision(suffix_inputs, peers=args.peers)
        rng = random.Random(0xF64)
        for places in range(30):
            check_positions(midpoint_pairs(rng, places), f"values near midpoints at scale {places}")
    check_structure()
    if args.peers:
        check_peers()


def check_positions(samples, description):
    points, values = zip(*samples)
    data = (b'{"features":[{"geometry":{"coordinates":[['
            + ",".join(points).encode("ascii") + b']]}}]}')
    expected = b"".join(values)
    for mode in ("coordinates", "polygon"):
        actual = invoke((RASON, mode), data)
        if len(actual) != len(expected):
            raise ValueError(f"{mode} expected {len(expected)} bytes, got {len(actual)}")
        for i, value in enumerate(values):
            if actual[i * 16:i * 16 + 16] != value:
                raise ValueError(f"{mode} incorrect rounding at point {i}: {points[i]}")
        print(f"{mode} checked {2 * len(points):,} {description}.")


def generated_polygons():
    rng = random.Random(8259)
    for i in range(20):
        rings = [[[rng.randint(-180000000, 180000000) / 1e6,
                   rng.randint(-90000000, 90000000) / 1e6] for _ in range(n)]
                 for n in (1, 2, 7, 16, 32, 64)]
        geometry = dict(name="測試", coordinates=rings, other=[0.25, {"k": "snow"}])
        doc = dict(features=[dict(id=42, geometry=geometry, tail=1)], extra=[{"z": 1e35}])
        data = json.dumps(doc, indent=2 if i % 2 == 0 else None, ensure_ascii=False).encode()
        if i % 3 == 1:
            data = data.replace(b"coordinates", br"coordina\u0074es")
        yield data


def check_peers():
    drivers = coordinate_drivers("polygon")
    for i, data in enumerate(generated_polygons()):
        expected = polygon.reference(data)
        for name, driver in drivers.items():
            if invoke(driver, data) != expected:
                raise ValueError(f"{name} disagrees on generated polygon {i}")
    print("All typed drivers and the index matched 20 generated polygons.")


def check_structure():
    # Only the typed benchmark driver promises a single feature and pairs.
    root = b'{"features":[{"geometry":{"coordinates":[[[1,2]]]}}]}'
    for coordinates in (b"[[[1]]]", b"[[[1,2,3]]]", b"[[[1e400,0]]]", b"[[[1,2],]]",
                        b"[[[1,2],null]]", b"[[[1,2],3,4]]", b"[[[1,2],[3,]]]",
                        b"[[[true,0]]]", b'[[["1",0]]]', b"[[[0,01]]]"):
        reject(root.replace(b"[[[1,2]]]", coordinates))
    for bad in (b"-", b"-.1", b"1.", b"1.e2", b"0.0.1", b"-00.1", b"+1.5",
                b"1.1e-", b"1.2E+", b"2.3\xff", b"1234567890123456789."):
        reject(root.replace(b"1,2", bad + b",2"))
    for bad in (b'{"features":[]}', b'{"features":[{}]}', root + b"[]",
                root.replace(b'{"geometry"', b'{"other":[0,],"geometry"'),
                root.replace(b'{"geometry"', b'{"geometry":{},"geometry"'),
                root.replace(b'{"geometry"', b'{"geometry":{"coordinates":[]}},{"geometry"')):
        reject(bad)
    escaped = root.replace(b"coordinates", br"coordina\u0074es")
    for data in (root, escaped, root.replace(b'{"geometry"', b'{"other":[1e400],"geometry"')):
        if invoke((RASON, "polygon"), data) != struct.pack("<dd", 1, 2):
            raise ValueError(f"unexpected typed polygon output on {data!r}")


def reject(data):
    child = subprocess.run([RASON, "polygon", "0"], input=data, capture_output=True, timeout=5)
    if child.returncode != 1 or child.stdout:
        raise ValueError(f"unexpected typed polygon result on {data!r}: {child!r}")


if __name__ == "__main__":
    main()
