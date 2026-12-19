"""Optional comparison of CLI output and syntax offsets against an older binary."""

import argparse
import json
from pathlib import Path
import random

from interop import compare_revisions


def cases():
    for offset in range(32, 64):
        for byte in range(256):
            yield b'"' + b"a" * offset + bytes([byte]) + b"b" * 48 + b'"'
    rng = random.Random(8259)
    pieces = ["a", "\n", "\x00", "\t", '"', "\\", "水", "🚀", "ü", "x"*31, "y"*32, "z"*33]
    for i in range(2048):
        text = "".join(rng.choices(pieces, k=rng.randrange(1, 30)))
        data = json.dumps({text: [text]}, ensure_ascii=bool(i % 2)).encode()
        index = rng.randrange(len(data))
        yield data[:index] + rng.randbytes(1) + data[index+1:]


def long_cases():
    # The byte offset of a rejection must survive both a failed vector
    # probe and a failed scalar tail. Vary how much ASCII can be reused.
    block = "水🚀é".encode() * 12
    for prefix in (0, 31, 32, 63, 64, 4096):
        for lane in range(32):
            head = b'["' + b"x" * prefix + block + b"z" * lane
            for unit in (b"", b"\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82"):
                # End at a quote, hit an escape or continue into another block.
                for suffix in (b"", b"\\n" + block, block):
                    yield head + unit + suffix + b'",true]'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--long", action="store_true", help="check long mixed runs in every CLI mode")
    args = parser.parse_args()
    inputs = long_cases() if args.long else cases()
    compare_revisions(args.before, inputs, rotate=not args.long)


if __name__ == "__main__":
    main()
