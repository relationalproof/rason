"""Check cursor positions and serialized values against an older Rason CLI."""

import argparse
from pathlib import Path

from interop import compare_revisions
from properties import container_cases, numeric_array_cases


def cases():
    yield from container_cases()
    yield from numeric_array_cases()
    # Place whitespace before every kind of token and separator, including
    # adjacent closing delimiters. Cross both SIMD widths and the scalar tail.
    tokens = [b"[", b"{", b'"k"', b":", b"[", b"false", b",", b"0", b"]", b"}", b"]"]
    for n in (0, 1, 2, 15, 30, 31, 32, 33, 62, 63, 64, 65, 96, 127):
        for indent in (b" ", b"\t", b" \r\n\t"):
            gap = b"\n" + indent * n
            for index in range(len(tokens) + 1):
                left = b"".join(tokens[:index]) + gap
                right = b"".join(tokens[index:])
                yield left + right
                yield left + b"\x0c" + right
                yield left + b"\x00" + right


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    compare_revisions(parser.parse_args().before, cases())
