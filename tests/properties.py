"""Deterministic grammar, round-trip, and corruption checks."""

from itertools import product
import json
import random
import re

from interop import decode, round_trip, run

# Integer SIMD starts after four digits. Fraction and exponent SIMD start
# after one. Cover both sides of each transition through three full blocks.
NUMBER_WIDTHS = (*range(1, 6), *range(30, 38), *range(63, 70), *range(96, 102), 256, 4096)
NUMBER = re.compile(rb"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


def numbers():
    # Compare the public parser against a second description of section 6.
    cases = set()
    for sign, whole, fraction, exponent in product(
        ("", "-", "+", "--"),
        ("", "0", "00", "01", "1", "90", "9007199254740993"),
        ("", ".", ".0", ".0010", "..1"),
        ("", "e", "E+", "e-", "e0", "E+001", "e-400", "E400", "e+-1"),
    ):
        cases.add((sign + whole + fraction + exponent).encode())
    for token in sorted(cases):
        if NUMBER.fullmatch(token):
            if run(token) != token + b"\n":
                raise AssertionError(f"number spelling changed: {token!r}")
        else:
            run(token, reject=True)
    print(f"Number grammar: {len(cases)} distinct tokens")


def number_boundaries():
    # Leave unread data after each token so even a short final run can use
    # the SIMD path. Separately check the same token right at EOF.
    cases = 0
    for n in NUMBER_WIDTHS:
        digits = b"7" * n
        for token in (digits, b"-" + digits + b".7", b"-0." + digits, b"1E-" + digits,
                      digits + b".1e+0", digits + b"e", digits + b".",
                      b"0" + digits, b"1.0" + digits + b"E+",
                      digits + b"\xff", b"1e-" + digits + b".0"):
            valid = NUMBER.fullmatch(token) is not None
            for data in (token, b"[" + token + b"," + b"9" * 72 + b"]"):
                output = run(data, reject=not valid)
                if valid and output != data + b"\n":
                    raise AssertionError(f"number changed at length {n}")
                cases += 1
    print(f"Number boundaries: {cases} documents")


def strings():
    # Include all control codes as both keys and values, and all scalar boundaries.
    points = [*range(32), 34, 47, 92, 127, 128, 0x7ff, 0x800, 0xd7ff, 0xe000,
              0xffff, 0x10000, 0x10ffff]
    for ascii_only in (True, False):
        data = json.dumps({chr(c): chr(c) for c in points}, ensure_ascii=ascii_only)
        round_trip(data.encode())
    for c in range(32):
        raw = bytes([c])
        run(b'"' + raw + b'"', reject=True)
        run(raw + b"0", reject=raw not in (b"\r", b"\n", b"\t"))
    print("Control characters, whitespace and UTF-8 boundaries passed")


def string_boundaries():
    # Exercise every lane of the second block, including UTF-8 sequences
    # that straddle a boundary or run into a quote/backslash.
    invalid = [b"\x80", b"\xc0\x80", b"\xc2", b"\xe0\x80\x80", b"\xed\xa0\x80",
               b"\xf4\x90\x80\x80", b"\xf0\x9f\x9a", b"\xff"]
    # The long suffix keeps the second block inside the SIMD validator
    # even when the first non-ASCII byte occurs at the start of that block.
    endings = (b'"', b'\\n' + b"x" * 40 + b'"', b"y" * 65 + b'"')
    for offset in range(32, 64):
        prefix = b'"' + b"x" * offset
        for ending in endings:
            for bad in invalid:
                run(prefix + bad + ending, reject=True)
            for good in ("é", "水", "🚀"):
                data = prefix + good.encode() + ending
                if run(data) != data + b"\n":
                    raise AssertionError(f"string changed at offset {offset}")
    print("String boundaries: 288 valid and 768 invalid UTF-8 documents")


def escaped_utf8_runs():
    # A backslash ends a run. Pending continuations must never carry
    # through an escape, even if removing the escape would repair the bytes.
    alphabet = "é水🚀" * 16
    for size in (63, 64, 65, 95, 96, 97, 127, 128, 129):
        for scalar in ("\u0080", "\u07ff", "\u0800", "\ud7ff", "\ue000",
                       "\uffff", "\U00010000", "\U0010ffff"):
            unit = scalar.encode()
            prefix = b"x" * (size - len(unit))
            text = prefix + unit + b"\\n" + alphabet.encode()
            data = b'{"' + text + b'":"' + text + b'"}'
            if run(data) != data + b"\n":
                raise AssertionError(f"escaped run changed at {size} bytes for {scalar!r}")
            broken = prefix + unit[:-1] + b"\\n" + unit[-1:] + alphabet.encode()
            run(b'"' + broken + b'"', reject=True)
    print("Escaped UTF-8 runs: 72 valid key/value pairs and 72 split scalars")


def mixed_string_runs():
    # Cover both positions of a reusable ASCII prefix and all block alignments
    # of the following UTF-8. Always include a complete token after the string.
    cases = 0
    for length in (31, 32, 33, 63, 64, 65, 4096):
        prefix = b"x" * length
        for lane in range(32):
            first = "水".encode() + b"y" * lane
            suffix = ("🚀é水" * 12).encode()
            text = prefix + first + suffix
            doc = b'{"' + text + b'":"' + text + b'\\n' + text + b'","z":0}'
            if run(doc) != doc + b"\n":
                raise AssertionError(f"mixed string changed at {length}, lane {lane}")
            # Break the last continuation before a backslash, leaving a
            # complete valid run on the other side of the escape.
            run(b'["' + text[:-1] + b'\\n' + text + b'",0]', reject=True)
            cases += 2
    print(f"Mixed ASCII and UTF-8 runs: {cases} documents")


def container_cases():
    # A complete tree includes empty siblings, every scalar kind and both
    # closing delimiters. Keep punctuation out of the string tokens.
    value = [{"a": [True, False, None, -12, "水", {}, []], "b": {"k": 0}}, [], {}]
    for indent in (None, "    ", "\t", " \t "):
        data = json.dumps(value, ensure_ascii=False, indent=indent).encode()
        yield data
        for i, c in enumerate(data):
            if c in b"[]{}:,":
                yield data[:i]
                for other in b"[]{}:,\x0b":
                    if other != c:
                        yield data[:i] + bytes([other]) + data[i + 1:]


def numeric_array_cases():
    # A comma at the root or before an unquoted object key cannot extend
    # an array. Only the innermost container determines that context.
    yield from (b"1,2", b'{"a":1,2}', b'[{"a":1,2}]', b'{"a":[1,2],"b":3}',
                b'{"a":1,"b":[2,3]}', b'[true,1,2,"x",3,4,{},5,6]')
    # Change member kind after a numeric prefix. A comma always needs
    # another value, even when whitespace ends the compact run.
    tails = (b"", b"0", b"-0.0E+40", b"null", b"true", b'"\\u0061"',
             b"[1,2]", b'{"x":[3,false]}', b"-", b"01", b"2.", b"9e-",
             b",0", b"]", b"}", b"\x00", b"\x0c", b"\xff")
    for count in (1, 2, 3, 32, 33):
        prefix = b"[" + b"1.25," * (count - 1) + b"-7"
        for gap in (b"", b" ", b"\t\r\n", b"\n" + b" " * 32):
            yield prefix + gap + b"]"
            yield prefix + gap
            yield prefix + gap + b" false]"
            for tail in tails:
                yield prefix + gap + b"," + gap + tail + b"]"
        for byte in range(256):
            yield prefix + bytes([byte]) + b"0]"


def container_boundaries(label, cases):
    accepted = rejected = 0
    for data in cases:
        try:
            expected = decode(data)
        except ValueError:
            run(data, reject=True)
            rejected += 1
        else:
            if decode(run(data), output=True) != expected:
                raise AssertionError(f"container value changed: {data!r}")
            accepted += 1
    print(f"{label}: {accepted} valid and {rejected} malformed documents")


def generated():
    rng = random.Random(8259)

    def text():
        return "".join(rng.choices('abé水🚀"\\/\x00\x1f\r\n', k=rng.randrange(16)))

    def value(depth):
        kind = rng.randrange(6 if depth else 4)
        if kind == 0:
            return None
        if kind == 1:
            return rng.choice([True, False])
        if kind == 2:
            return rng.randrange(-(10**35), 10**35)
        if kind == 3:
            return text()
        if kind == 4:
            return [value(depth - 1) for _ in range(rng.randrange(6))]
        return {text(): value(depth - 1) for _ in range(rng.randrange(6))}

    for i in range(500):
        doc = json.dumps(value(6), ensure_ascii=i % 2 == 0, indent=i % 3 or None).encode()
        at = rng.randrange(len(doc) + 1)
        try:
            round_trip(doc)
            run(doc[:at] + b"\x00" + doc[at:], reject=True)
        except Exception as error:
            raise AssertionError(f"seed 8259, document {i}, byte {at}: {error}") from error
    print("500 generated documents and 500 NUL insertions passed")


if __name__ == "__main__":
    numbers()
    number_boundaries()
    strings()
    string_boundaries()
    escaped_utf8_runs()
    mixed_string_runs()
    container_boundaries("Container boundaries", container_cases())
    container_boundaries("Numeric arrays", numeric_array_cases())
    generated()
