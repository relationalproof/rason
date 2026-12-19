"""Exercise both sides of exact binary64 ties using only integer arithmetic."""

import struct
import subprocess

from run import RASON, invoke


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


def main():
    points, values = zip(*positions())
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
        print(f"{mode} checked {2 * len(points):,} signed quarter, halfway and three-quarter values.")
    check_structure()


def check_structure():
    # Only the typed benchmark driver promises a single feature and pairs.
    root = b'{"features":[{"geometry":{"coordinates":[[[1,2]]]}}]}'
    for coordinates in (b"[[[1]]]", b"[[[1,2,3]]]", b"[[[1e400,0]]]", b"[[[1,2],]]",
                        b"[[[1,2],null]]", b"[[[1,2],3,4]]", b"[[[1,2],[3,]]]",
                        b"[[[true,0]]]", b'[[["1",0]]]', b"[[[0,01]]]"):
        reject(root.replace(b"[[[1,2]]]", coordinates))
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
