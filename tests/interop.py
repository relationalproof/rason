"""Black-box checks for the Rattle CLI. Python never converts a number to float."""

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bazel-bin/cli/rason_cli"


@dataclass(frozen=True)
class Number:
    spelling: str


def invalid_constant(token):
    raise ValueError(f"non-JSON number {token}")


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate output key")
    return obj


def decode(data, *, output=False):
    return json.loads(
        data.decode("utf-8"),
        parse_int=Number,
        parse_float=Number,
        parse_constant=invalid_constant,
        object_pairs_hook=unique_object if output else None,
    )


def run(data, *, pretty=False, reject=False):
    cmd = [CLI, "--pretty"] if pretty else [CLI]
    proc = subprocess.run(cmd, input=data, capture_output=True, timeout=5)
    expected = 1 if reject else 0
    if proc.returncode != expected or (reject and proc.stdout):
        raise AssertionError(
            f"expected status {expected}, got {proc.returncode}, "
            f"stdout={proc.stdout[:120]!r}, stderr={proc.stderr[:120]!r}"
        )
    if not pretty:
        checked = subprocess.run([CLI, "--validate"], input=data, capture_output=True, timeout=5)
        if (checked.returncode, checked.stdout, checked.stderr) != (proc.returncode, b"", proc.stderr):
            raise AssertionError(f"validation mismatch for {data[:120]!r}: "
                                 f"{proc.stderr[:100]!r} vs {checked.stderr[:100]!r}")
        indexed = subprocess.run([CLI, "--document"], input=data, capture_output=True, timeout=5)
        if (indexed.returncode, indexed.stdout, indexed.stderr) != (proc.returncode, proc.stdout, proc.stderr):
            raise AssertionError(f"document mismatch for {data[:120]!r}: "
                                 f"{proc.stderr[:100]!r} vs {indexed.stderr[:100]!r}")
    return proc.stdout


def round_trip(data):
    expected = decode(data)
    compact = run(data)
    for encoded in (compact, run(data, pretty=True)):
        if decode(encoded, output=True) != expected:
            raise AssertionError(f"value changed in {encoded[:120]!r}")
        if run(encoded) != compact:
            raise AssertionError("reparsing changed compact output")
