"""Exercise both sides of exact binary64 ties using only integer arithmetic."""

import struct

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
    actual = invoke((RASON, "coordinates"), data)
    if len(actual) != len(expected):
        raise ValueError(f"expected {len(expected)} bytes, got {len(actual)}")
    for i, value in enumerate(values):
        if actual[i * 16:i * 16 + 16] != value:
            raise ValueError(f"incorrect rounding at point {i}: {points[i]}")
    print(f"Checked {2 * len(points):,} signed quarter, halfway and three-quarter values.")


if __name__ == "__main__":
    main()
