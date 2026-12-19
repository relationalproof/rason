"""Compare numeric spellings and exact diagnostics with a previous CLI."""

import argparse
from pathlib import Path

from interop import compare_revisions
from properties import NUMBER_WIDTHS


def cases():
    # Each probe is followed by a digit so decimal and exponent transitions
    # can succeed. The zero, decimal and exponent states allow different bytes.
    for prefix in (b"-0", b"-7", b"0.1", b"7E-1"):
        for value in range(256):
            token = prefix + bytes([value]) + b"7"
            yield token
            yield b"[" + token + b"," + b"9" * 72 + b"]"

    # Place suffixes before, at and after block boundaries. Test a short
    # tail at EOF and force SIMD lookahead inside an object.
    for width in NUMBER_WIDTHS:
        digits = b"3" * width
        for part in (digits, b"-" + digits, b"-0." + digits, b"1e+" + digits):
            for suffix in (b"", b".", b".7", b"E", b"e-", b"E+2", b".3e-2",
                           b"\xff", b"\x00", b"\t", b"]", b","):
                yield part + suffix
                yield b'{"k":' + part + suffix + b',"x":' + b"5" * 72 + b"}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    compare_revisions(parser.parse_args().before, cases())
