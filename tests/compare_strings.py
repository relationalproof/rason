"""Optional comparison of CLI output and syntax offsets against an older binary."""

import argparse
import json
from pathlib import Path
import random
import subprocess

from interop import CLI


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


def outcome(binary, mode, data):
    proc = subprocess.run([binary, *mode], input=data, capture_output=True, timeout=5)
    if proc.returncode not in (0, 1):
        raise AssertionError(f"{binary} exited with {proc.returncode}: {proc.stderr[:120]!r}")
    if proc.returncode and not proc.stderr.startswith(b"invalid JSON at byte "):
        raise AssertionError(f"unexpected rejection: {proc.stderr[:120]!r}")
    return proc.returncode, proc.stdout, proc.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    before = parser.parse_args().before.resolve()
    modes = [(), ("--document",), ("--validate",)]
    rejected = 0
    for count, data in enumerate(cases(), 1):
        mode = modes[count % len(modes)]
        old = outcome(before, mode, data)
        new = outcome(CLI, mode, data)
        if old != new:
            raise AssertionError(f"case {count}, {mode}, {data!r}: {old!r} != {new!r}")
        rejected += old[0]
    print(f"{count} identical results including {rejected} syntax error offsets")


if __name__ == "__main__":
    main()
