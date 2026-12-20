import hashlib
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import polygon
from report import audit, fixtures
from run import measure
from scans import (
    array_inputs, boundary_inputs, decimal_inputs, fused_inputs, inputs, split_inputs, string_inputs, structure_inputs,
    tokens, unicode_inputs,
)


class ScansTest(unittest.TestCase):
    @patch("builtins.print")
    @patch("scans.os.sched_setaffinity")
    def test_saved_executable_identity_is_checked_before_writing(self, affinity, output):
        from scans import main
        with TemporaryDirectory() as tmp:
            old, new, out = [Path(tmp, name) for name in ("old", "new", "report.json")]
            old.write_bytes(b"baseline")
            new.write_bytes(b"candidate")
            argv = ["scans.py", "--before", str(old), "--candidate", str(new), "--out", str(out)]
            with patch("sys.argv", argv), patch("scans.cases", return_value=[]):
                main()
                hashes = json.loads(out.read_bytes())["settings"]["binary_sha256"]
                self.assertEqual(hashes["rason"], hashlib.sha256(new.read_bytes()).hexdigest())
                out.unlink()

                def replace(*args, **kwargs):
                    new.write_bytes(b"recompiled")
                    return []

                with patch("scans.cases", side_effect=replace):
                    with self.assertRaisesRegex(ValueError, "executable changed"):
                        main()
                self.assertFalse(out.exists())

    def test_tokens(self):
        self.assertNotEqual(tokens(b"[1.00]"), tokens(b"[1.0]"))
        self.assertNotEqual(tokens(b"[1]"), tokens(b"[true]"))
        self.assertNotEqual(tokens(b"[-0]"), tokens(b"[0]"))

    @patch("scans.corpus", return_value=[])
    def test_decimal_scale(self, _):
        for name, data in inputs(42):
            if name.startswith("fraction-"):
                n = int(name.split("-")[1])
                values = json.loads(data, parse_float=str)
                self.assertEqual(len(values) * n, 262144)
                self.assertTrue(all(len(x.split(".")[1]) == n for x in values))

    @patch("scans.corpus", return_value=[])
    @patch("scans.documents", return_value=iter([("github", b"{}")]))
    def test_string_byte_lengths(self, documents, corpus):
        lengths = []
        for name, data in string_inputs(42):
            if name.startswith(("ascii-", "utf8-")):
                n = int(name.split("-")[1])
                strings = json.loads(data)
                self.assertEqual(len(strings), 262144 // n)
                self.assertTrue(all(len(s.encode()) == n for s in strings))
                lengths.append(n)
        self.assertEqual(lengths, [4, 12, 32, 128, 4096, 28, 896, 7168])

    @patch("scans.string_inputs", return_value=[])
    def test_long_string_controls(self, _):
        fixtures = dict(unicode_inputs(42))
        self.assertEqual(len(fixtures), 11)
        for name, data in fixtures.items():
            n = int(name.split("-")[1])
            strings = json.loads(data)
            self.assertEqual(len(strings), 262144 // n)
            self.assertTrue(all(len(s.encode()) == n for s in strings))
            self.assertEqual(strings[0].isascii(), name.startswith("ascii-"))

    @patch("scans.unicode_inputs", return_value=[])
    def test_moving_one_scalar_keeps_the_payload_size(self, _):
        fixtures = dict(fused_inputs(42))
        self.assertEqual(len(fixtures), 6)
        for size in (128, 1024, 8192):
            early = json.loads(fixtures[f"early-{size}"])
            late = json.loads(fixtures[f"late-{size}"])
            self.assertEqual(len(early), 262144 // size)
            self.assertEqual(len(late), len(early))
            self.assertTrue(all(s == "水" + "x" * (size - 3) for s in early))
            self.assertEqual(late, [s[::-1] for s in early])

    @patch("scans.corpus", return_value=[])
    @patch("scans.documents", return_value=iter([("github", b"{}")]))
    def test_structure_layouts(self, documents, corpus):
        fixtures = dict(structure_inputs(42))
        layouts = [d for n, d in fixtures.items() if n.startswith("layout-")]
        self.assertEqual(len(set(layouts)), 4)
        expected = tokens(fixtures["layout-compact"])
        for data in layouts:
            self.assertEqual(tokens(data), expected)
        self.assertEqual(len(tokens(fixtures["empty-containers"])), 16384)
        root = tokens(fixtures["deep"])
        for _ in range(63):
            root = root[0]["a"]
        self.assertEqual(root, ("number", "0"))

    @patch("scans.inputs", return_value=[])
    def test_decimal_runs(self, _):
        cases = dict(decimal_inputs(42))
        self.assertEqual(len(cases), 15)
        for width in (2, 15, 32, 33, 65):
            runs = []
            for name, prefix in (("integer", "-"), ("decimal", "-23."), ("exponent", "1E-")):
                values = json.loads(cases[f"{name}-{width}"], parse_int=str, parse_float=str)
                self.assertEqual(len(values), 2048)
                self.assertTrue(all(v.startswith(prefix) and len(v) == width + len(prefix)
                                    for v in values))
                runs.append([v[len(prefix):] for v in values])
            self.assertEqual(runs[0], runs[1])
            self.assertEqual(runs[1], runs[2])

    @patch("scans.structure_inputs", return_value=[])
    def test_array_shapes_reuse_every_number(self, _):
        cases = dict(array_inputs(42))
        expected = tokens(cases["flat-decimals"])
        self.assertEqual(len(expected), 16384)
        self.assertEqual(tokens(cases["spaced-decimals"]), expected)
        alternate = tokens(cases["alternating"])
        self.assertEqual(alternate[::2], expected)
        self.assertEqual(alternate[1::2], [None] * len(expected))
        for width in (1, 2, 3, 4, 8, 32, 1024):
            rows = tokens(cases[f"rows-{width}"])
            self.assertEqual([x for row in rows for x in row], expected)
            self.assertTrue(all(len(row) == width for row in rows[:-1]))
            self.assertEqual(len(rows[-1]), len(expected) % width or width)

    @patch("scans.inputs", return_value=[("digits", b"1")])
    @patch("scans.string_inputs", return_value=[("text", b'"hi"')])
    @patch("scans.unicode_inputs", return_value=[("unicode", b'"ok"')])
    @patch("scans.fused_inputs", return_value=[("late", b'"end"')])
    @patch("scans.structure_inputs", return_value=[("deep", b"[{}]")])
    @patch("scans.decimal_inputs", return_value=[("integer-2", b"[-77]")])
    @patch("scans.array_inputs", return_value=[("rows-1", b"[[1]]")])
    def test_archived_and_current_scan_suites(
            self, arrays, decimal, structure, fused, unicode, strings, numbers):
        for settings, source in [
            ({}, numbers), ({"strings": False}, numbers), ({"strings": True}, strings),
            ({"suite": "numbers"}, numbers), ({"suite": "strings"}, strings),
            ({"suite": "utf8"}, unicode), ({"suite": "fused"}, fused),
            ({"suite": "structure"}, structure), ({"suite": "decimals"}, decimal),
            ({"suite": "arrays"}, arrays),
        ]:
            with self.subTest(settings=settings):
                name, data = source.return_value[0]
                self.assertEqual(
                    list(fixtures(dict(only="scans", seed=42, **settings))),
                    [("document/" + name, data), ("parse/" + name, data)],
                )

    @patch("scans.corpus", return_value=[])
    def test_float_controls_preserve_all_bits(self, _):
        settings = dict(only="scans", seed=42, suite="floats")
        data = dict(fixtures(settings))
        self.assertEqual(set(data), {"polygon/" + k for k in ("fixed", "integer", "long", "exponent")})
        expected = polygon.reference(data["polygon/fixed"])
        self.assertEqual(len(expected), 16384 * 8)
        for case in ("long", "exponent"):
            self.assertEqual(polygon.reference(data["polygon/" + case]), expected)
        self.assertNotEqual(polygon.reference(data["polygon/integer"]), expected)

    @patch("scans.float_inputs", return_value=[])
    def test_fraction_widths_share_prefixes(self, _):
        data = dict(fixtures(dict(only="scans", suite="fractions", seed=42)))

        def spellings(case):
            doc = json.loads(data["polygon/" + case], parse_float=str)
            rings = doc["features"][0]["geometry"]["coordinates"]
            return [x for ring in rings for point in ring for x in point]

        full = spellings("width-17")
        self.assertEqual(len(full), 16384)
        widths = {7, 8, 9, 12, 15, 16, 17}
        for w in widths:
            self.assertEqual(spellings(f"width-{w}"), [x[:len(x) - 17 + w] for x in full])
        mixed = spellings("mixed")
        self.assertEqual({len(x.split(".")[1]) for x in mixed}, widths)
        self.assertTrue(all(x.startswith(y) for x, y in zip(full, mixed)))

    @patch("scans.float_inputs", return_value=[])
    def test_all_tail_widths_extend_archived_suite(self, _):
        def cases(suite):
            return dict(fixtures(dict(only="scans", suite=suite, seed=8259)))

        data = cases("tails")
        self.assertTrue(cases("fractions").items() <= data.items())
        self.assertEqual(len(data), 19)
        for width in [*range(1, 18), None]:
            name = f"width-{width}" if width else "mixed-all"
            doc = json.loads(data["polygon/" + name], parse_float=str)
            rings = doc["features"][0]["geometry"]["coordinates"]
            values = [x for ring in rings for point in ring for x in point]
            self.assertEqual(len(values), 16384)
            self.assertEqual({len(x.split(".")[1]) for x in values}, {width} if width else set(range(1, 18)))

    def test_midpoint_inputs_straddle_exact_boundary_with_identical_results(self):
        outputs = set()
        sizes = set()
        schedules = {}
        for name, data in fixtures(dict(only="scans", suite="midpoints", seed=42)):
            encoded = polygon.reference(data)
            outputs.add(encoded)
            sizes.add(len(data))
            doc = json.loads(data, parse_float=str)
            [points] = doc["features"][0]["geometry"]["coordinates"]
            self.assertEqual(len(points), 2048)
            near = []
            for (left, right), (a, b) in zip(points, struct.iter_unpack("<dd", encoded), strict=True):
                self.assertEqual((len(left), len(right)), (20, 20))
                self.assertTrue(64 <= a < b < 100)
                self.assertEqual(b - a, 2**-46)
                # Recover the exact midpoint from the two decoded neighbors.
                midpoint = int(a * 2**46) + int(b * 2**46)
                low = midpoint * 10**17 // 2**47
                offset = low - int(left.replace(".", ""))
                self.assertIn(offset, (0, 355))
                self.assertEqual(int(right.replace(".", "")), low + 1 + offset)
                near.append(offset == 0)
            schedules[name.removeprefix("polygon/midpoint-")] = near
        self.assertEqual((len(sizes), len(outputs)), (1, 1))
        self.assertEqual(schedules["near"], [True] * 2048)
        self.assertEqual(schedules["far"], [False] * 2048)
        self.assertEqual(schedules["grouped"], [False] * 1024 + [True] * 1024)
        self.assertEqual(schedules["alternating"], [False, True] * 1024)
        self.assertEqual(sum(schedules["shuffled"]), 1024)
        self.assertEqual(len({tuple(x) for x in schedules.values()}), 5)

    def test_width_order_preserves_spelling_counts_size_and_binary_output(self):
        cases = dict(fixtures(dict(only="scans", suite="widths", seed=42)))
        self.assertEqual(len(cases), 21)
        permutations = set()
        for width in (1, 7, 8, 9, 10, 14, 16):
            controls = []
            for order in ("grouped", "alternating", "shuffled"):
                data = cases[f"polygon/widths-{order}-{width}"]
                doc = json.loads(data, parse_float=str)
                rings = doc["features"][0]["geometry"]["coordinates"]
                values = [x for ring in rings for point in ring for x in point]
                self.assertEqual(len(values), 4096)
                for a, b in zip(values[:2048], values[2048:], strict=True):
                    short, long = sorted((a, b), key=len)
                    self.assertEqual(len(short.split(".")[1]), width)
                    self.assertEqual(long, short + "0")
                flags = tuple(len(x.split(".")[1]) > width for x in values[:2048])
                if order == "grouped":
                    self.assertFalse(any(flags))
                elif order == "alternating":
                    self.assertEqual(flags, (False, True) * 1024)
                else:
                    self.assertEqual(sum(flags), 1024)
                    self.assertTrue(800 < sum(x != y for x, y in zip(flags, flags[1:])) < 1200)
                    permutations.add(flags)
                controls.append((len(data), sorted(values), polygon.reference(data)))
            self.assertEqual(controls[0], controls[1])
            self.assertEqual(controls[0], controls[2])
        self.assertEqual(len(permutations), 1)

    def test_blends_only_change_the_order_of_integers_and_fractions(self):
        cases = dict(fixtures(dict(only="scans", suite="blends", seed=42)))
        self.assertEqual(len(cases), 12)
        permutations = set()
        for width in (8, 11, 16, 18):
            pairs = []
            for order in ("grouped", "alternating", "shuffled"):
                data = cases[f"polygon/blend-{order}-{width}"]
                doc = json.loads(data, parse_int=str, parse_float=str)
                rings = doc["features"][0]["geometry"]["coordinates"]
                values = [x for ring in rings for point in ring for x in point]
                kinds = tuple("." in x for x in values)
                if order == "grouped":
                    self.assertEqual(kinds, (False,) * 4096 + (True,) * 4096)
                elif order == "alternating":
                    self.assertEqual(kinds, (False, True) * 4096)
                else:
                    self.assertTrue(3000 < sum(x != y for x, y in zip(kinds, kinds[1:])) < 5000)
                    permutations.add(kinds)
                ints = [x for x in values if "." not in x]
                decimals = [x for x in values if "." in x]
                self.assertEqual({len(x.removeprefix("-")) for x in ints}, {width})
                self.assertEqual({len(x.split(".")[1]) for x in decimals}, {width - 2})
                self.assertEqual(ints, [x.replace(".", "") for x in decimals])
                pairs.append((ints, decimals, len(data)))
            self.assertEqual(pairs[0], pairs[1])
            self.assertEqual(pairs[0], pairs[2])
        self.assertEqual(len(permutations), 1)

    def test_compact_widths_signs_points_and_permutation(self):
        cases = dict(fixtures(dict(only="scans", suite="compact", seed=8259)))
        self.assertEqual(len(cases), 24)

        def numbers(label):
            doc = json.loads(cases["polygon/" + label], parse_int=str, parse_float=str)
            rings = doc["features"][0]["geometry"]["coordinates"]
            return [x for ring in rings for point in ring for x in point]

        full = numbers("int-14")
        self.assertEqual(len(full), 8192)
        self.assertEqual({x.startswith("-") for x in full}, {False, True})
        grouped = []
        for width in range(1, 15):
            values = numbers(f"int-{width}")
            self.assertEqual(values, [x[:len(x) - 14 + width] for x in full])
            grouped.extend(values[:512])
        self.assertEqual(numbers("int-grouped"), grouped)
        shuffled = numbers("int-shuffled")
        self.assertNotEqual(shuffled, grouped)
        self.assertCountEqual(shuffled, grouped)
        for whole in range(1, 9):
            values = numbers(f"point-{whole}")
            self.assertEqual({len(x.removeprefix("-").split(".")[0]) for x in values}, {whole})
            self.assertEqual([x.replace(".", "") for x in values], numbers("int-9"))

    def test_integer_bins_keep_boundaries_and_peer_range(self):
        cases = dict(fixtures(dict(only="scans", suite="integers", seed=42)))
        self.assertEqual(len(cases), 9)
        for label, data in cases.items():
            rings = json.loads(data)["features"][0]["geometry"]["coordinates"]
            values = [v for ring in rings for point in ring for v in point]
            self.assertEqual(len(values), 8192)
            self.assertTrue(all(type(v) is int and -(1 << 63) <= v < 1 << 64 for v in values))
            if label.endswith(("unsigned-19", "digits-20")):
                self.assertTrue(all(v >= 1 << 63 for v in values))
            else:
                self.assertTrue(all((v < 0) == (i % 2 == 1) for i, v in enumerate(values)))
            if label.endswith("exact-16"):
                self.assertEqual(max(map(abs, values)), 1 << 53)
            if label.endswith("large-16"):
                self.assertEqual(min(map(abs, values)), (1 << 53) + 1)
            if label.endswith("digits-20"):
                self.assertEqual(max(values), (1 << 64) - 1)

    def test_sticky_bit_changes_only_the_fraction(self):
        cases = dict(fixtures(dict(only="scans", suite="sticky", seed=42)))
        self.assertEqual(len(cases), 18)
        for width in (2, 12, 33, 65, 256, 2048):
            heads = None
            for name, n in (("zero", 0), ("early", 10 ** (width - 1)), ("late", 1)):
                data = cases[f"polygon/sticky-{name}-{width}"]
                rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
                whole, tail = zip(*(v.split(".") for ring in rings for pair in ring for v in pair))
                self.assertEqual(set(tail), {str(n).zfill(width)})
                if heads is None:
                    heads = whole
                    self.assertTrue(all(len(v.lstrip("-")) == 19 and v.startswith("-") == bool(i % 2)
                                        for i, v in enumerate(heads)))
                self.assertEqual(whole, heads)

    def test_scale_preserves_19_digits_signs_and_order(self):
        cases = split_inputs(42)
        reference = None
        for width, (label, data) in zip((*range(1, 19), "mixed"), cases, strict=True):
            self.assertEqual(label, f"whole-{width}")
            rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
            values = [v for ring in rings for point in ring for v in point]
            self.assertEqual(len(values), 8192)
            points = {v.lstrip("-").index(".") for v in values}
            self.assertEqual(points, set(range(1, 19)) if width == "mixed" else {width})
            digits = [int(v.replace(".", "")) for v in values]
            if reference is None:
                self.assertEqual(digits[:2], [10**18, 1 - 10**19])
                self.assertTrue(all(10**18 <= abs(n) < 10**19 and (n < 0) == (i % 2 == 1)
                                    for i, n in enumerate(digits)))
                reference = digits
            self.assertEqual(digits, reference)

    def test_boundary_splits_change_only_the_sign_and_point(self):
        cases = dict(boundary_inputs(42))
        self.assertEqual(len(cases), 18)
        reference = None
        for width in (1, 4, 11, 18, 19, "mixed"):
            def values(order):
                data = cases[f"digits20-{width}-{order}"]
                rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
                return [v for ring in rings for point in ring for v in point]

            positive = values("positive")
            self.assertEqual(len(positive), 8192)
            self.assertEqual({x.index(".") for x in positive}, set(range(1, 20)) if width == "mixed" else {width})
            digits = [int(v.replace(".", "")) for v in positive]
            if reference is None:
                self.assertEqual(digits[:4], [10**19, (1 << 64) - 1, 1 << 64, 10**20 - 1])
                self.assertTrue(all(10**19 <= n < 10**20 for n in digits))
                reference = digits
            self.assertEqual(digits, reference)
            self.assertEqual(values("negative"), ["-" + x for x in positive])
            self.assertEqual(values("alternating"), ["-" + x if i % 2 else x for i, x in enumerate(positive)])

    def test_coefficient_order_and_decimal_scale_are_independent(self):
        cases = dict(fixtures(dict(only="scans", suite="coefficients", seed=42)))
        self.assertEqual(len(cases), 24)
        reference = {}
        for width in (8, 9, 12, 14, 15, 16):
            for order in ("low", "high", "grouped", "shuffled"):
                data = cases[f"polygon/{order}-{width}"]
                rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
                values = [v for ring in rings for point in ring for v in point]
                self.assertEqual(len(values), 8192)
                self.assertTrue(all(len(v.split(".")[1]) == width for v in values))
                digits = [int(v.replace(".", "")) for v in values]
                self.assertEqual(digits, reference.setdefault(order, digits))
        self.assertEqual(max(reference["low"]), 1 << 53)
        self.assertEqual(min(reference["high"]), (1 << 53) + 1)
        self.assertEqual(reference["grouped"], reference["low"][::2] + reference["high"][::2])
        self.assertCountEqual(reference["shuffled"], reference["grouped"])
        self.assertNotEqual(reference["shuffled"], reference["grouped"])

    def test_cutoffs_keep_the_same_offsets_and_permutation(self):
        cases = dict(fixtures(dict(only="scans", suite="cutoffs", seed=8259)))
        self.assertEqual(len(cases), 28)
        reference = {}
        for label, first in (("decimal", 10**15), ("binary", (1 << 53) + 1)):
            for width in (1, 8, 9, 12, 13, 14, 15):
                for order in ("grouped", "shuffled"):
                    data = cases[f"polygon/{label}-{order}-{width}"]
                    rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
                    values = [v for ring in rings for point in ring for v in point]
                    self.assertEqual(len(values), 8192)
                    self.assertEqual({len(x.split(".")[1]) for x in values}, {width})
                    offsets = [int(v.replace(".", "")) - first for v in values]
                    self.assertEqual(offsets, reference.setdefault(order, offsets))
        grouped = reference["grouped"]
        self.assertEqual(max(grouped[:4096]), -1)
        self.assertEqual(min(grouped[4096:]), 0)
        self.assertCountEqual(reference["shuffled"], grouped)
        self.assertNotEqual(reference["shuffled"], grouped)

    def test_suffix_inputs_extend_the_same_signed_prefixes(self):
        cases = fixtures(dict(only="scans", suite="suffixes", seed=42))
        widths = (20, 30, 50, 51, 52, 60, 61, 62, 63, 82, 83, 84, 128, 256, 512, 1024, 2048)
        previous = None
        for width, (label, data) in zip(widths, cases, strict=True):
            self.assertEqual(label, f"polygon/dense-{width}")
            rings = json.loads(data, parse_float=str)["features"][0]["geometry"]["coordinates"]
            values = [v for ring in rings for point in ring for v in point]
            self.assertEqual(len(values), min(8192, 2 * (262144 // width)))
            for i, text in enumerate(values):
                self.assertTrue(text.startswith("-0." if i % 2 else "0."))
                self.assertEqual(len(text.split(".")[1]), width)
                if previous is not None:
                    self.assertTrue(text.startswith(previous[i]))
            previous = values

    def test_sign_order_preserves_magnitudes_and_input_size(self):
        data = dict(fixtures(dict(only="scans", suite="signs", seed=42)))
        self.assertEqual(len(data), 18)
        for width in (1, 6, 8, 15, 19, 20):
            docs = [data[f"polygon/{order}-{width}"] for order in ("grouped", "alternating", "shuffled")]
            self.assertEqual(len(set(map(len, docs))), 1)
            self.assertEqual(len({doc.replace(b"-", b"") for doc in docs}), 1)
            signs = []
            for doc in docs:
                rings = json.loads(doc, parse_float=str)["features"][0]["geometry"]["coordinates"]
                values = [v for ring in rings for point in ring for v in point]
                self.assertTrue(all(len(v.split(".")[1]) == width for v in values))
                signs.append([v.startswith("-") for v in values])
            self.assertEqual(signs[0], [False] * 8192 + [True] * 8192)
            self.assertEqual(signs[1], [False, True] * 8192)
            self.assertEqual(sum(signs[2]), 8192)
            self.assertNotIn(signs[2], signs[:2])

    def test_precision_sweep_holds_digits_fixed_across_signs_and_widths(self):
        data = dict(fixtures(dict(only="scans", suite="precision", seed=42)))
        self.assertEqual(len(data), 33)

        def spellings(sign, width):
            doc = json.loads(data[f"polygon/{sign}-{width}"], parse_float=str)
            rings = doc["features"][0]["geometry"]["coordinates"]
            return [x for ring in rings for point in ring for x in point]

        full = spellings("positive", 62)
        self.assertEqual(len(full), 16384)
        self.assertTrue(all(s.startswith("0.") and len(s) == 64 for s in full))
        for width in (17, 18, 19, 20, 24, 28, 29, 30, 60, 61, 62):
            positive = [x[:width + 2] for x in full]
            self.assertEqual(spellings("positive", width), positive)
            self.assertEqual(spellings("negative", width), ["-" + x for x in positive])
            self.assertEqual(spellings("signed", width),
                             [("-" if i % 2 else "") + x for i, x in enumerate(positive)])

    @patch("scans.inputs", return_value=[("sample", b"[1]")])
    def test_revision_ratio_and_audit(self, _):
        def invoke(driver, data, count=0):
            if count:
                return str(count * driver).encode()
            return b"[1]"

        with patch("run.invoke", side_effect=invoke):
            result = measure({"rason": 1000000, "before": 2000000}, b"[1]", b"[1]",
                             2, 1, reference="before", sample=invoke)
        self.assertEqual(result["paired_speedups"], [2, 2])
        report = {"settings": dict(only="scans", seed=42, rounds=2),
                  "cases": {"document/sample": result, "parse/sample": result}}
        audit(report)
        result["speedup"] = 10
        with self.assertRaisesRegex(ValueError, "inconsistent ratios"):
            audit(report)


if __name__ == "__main__":
    unittest.main()
