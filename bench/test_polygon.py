"""Check the bitwise reference and archived coordinate comparisons offline."""

import struct
import unittest
from unittest.mock import patch

import polygon
from check_floats import (
    compact_positions, distant_midpoints, fixed_pair, integer_ties, normalization_edges,
    precision_reference, whole_midpoints, whole_residues,
)
from peers import coordinate_cases, coordinate_drivers, dom
from report import audit, fixtures
from run import measure
from scans import polygon_bytes


class PolygonTest(unittest.TestCase):
    def test_fixed_oracle_rounds_ties_and_carries(self):
        for n, places, bits in [
            (0, 2, 0), (1, 1, 0x3fb999999999999a),
            ((1 << 53) + 1, 0, 0x4340000000000000),
            ((1 << 53) + 3, 0, 0x4340000000000002),
            ((1 << 54) - 1, 0, 0x4350000000000000),
        ]:
            text, expected = fixed_pair(n, places)
            self.assertEqual(expected, struct.pack("<QQ", bits, bits | (1 << 63)))
            self.assertEqual(polygon.reference(polygon.PROBE.replace(b"[-0.0,0.1]", text.encode()))[:16],
                             expected)

    def test_precision_reference_keeps_sign_and_midpoint_neighbors(self):
        data = (b'{"features":[{"geometry":{"coordinates":['
                b'[[0.0,-0.0]],[[0.50000000000000005551,-0.50000000000000005552]]]}}]}')
        self.assertEqual(precision_reference(data), struct.pack(
            "<4Q", 0, 1 << 63, 0x3fe0000000000000, 0xbfe0000000000001))

    def test_normalization_edges_cover_both_sides_of_each_shift(self):
        seen = set()
        for text, bits in normalization_edges():
            data = polygon_bytes(text[1:-1].split(","))
            self.assertEqual(polygon.reference(data), bits)
            whole, fraction = text[1:].split(",")[0].split(".")
            digits = whole.lstrip("0") + fraction
            prefix, tail = int(digits[:19]), digits[19:]
            self.assertIn(len(tail), (1, 33))
            self.assertIn(set(tail), ({"0"}, {"9"}))
            seen.add(prefix)
        self.assertEqual(seen, {(1 << e) + d for e in range(59, 64) for d in (-1, 0, 1)})

    def test_compact_positions_cover_each_whole_part_and_width(self):
        cases = iter(compact_positions())
        for width in range(1, 18):
            for whole in range(1000):
                for digit in "039":
                    text, bits = next(cases)
                    number = f"{whole}.{digit * width}"
                    self.assertEqual(text, f"[{number},-{number}]")
                    self.assertEqual(bits, struct.pack("<dd", float(number), -float(number)))
        self.assertIsNone(next(cases, None))

    def test_integer_ties_match_round_to_nearest_even(self):
        cases = list(integer_ties())
        self.assertEqual(len(cases), 99)
        for i in range(0, len(cases), 3):
            group = cases[i:i + 3]
            low, tie, high = [struct.unpack("<QQ", bits)[0] for _, bits in group]
            self.assertEqual(high, low + 1)
            self.assertEqual(tie, low + (low & 1))
            for text, bits in group:
                data = polygon_bytes(text[1:-1].split(","))
                self.assertEqual(precision_reference(data), bits)
                self.assertEqual(polygon.reference(data)[:16], bits)

    def test_fraction_only_changes_rounding_on_a_tie_with_even_lower_neighbor(self):
        samples = iter(whole_residues())
        changes = []
        for zero, small, large in zip(samples, samples, samples, strict=True):
            self.assertEqual(small[1], large[1])
            if zero[1] != small[1]:
                changes.append(int(zero[0][1:].split(".")[0]))
        self.assertEqual(changes, [max(10**18, 1 << e) + (1 << (e - 53)) for e in range(59, 64)])

    def test_whole_midpoint_neighbors_keep_the_decimal_point_and_both_signs(self):
        cases = list(whole_midpoints())
        self.assertEqual(len(cases), 5 * 3 * 13 * 3)
        for i in range(0, len(cases), 3):
            group = cases[i:i + 3]
            low, equal, high = [struct.unpack("<QQ", bits)[0] for _, bits in group]
            self.assertEqual(high, low + 1)
            self.assertEqual(equal, low + (low & 1))
            for text, bits in group:
                positive, negative = text[1:-1].split(",")
                self.assertEqual(positive.index("."), 19)
                self.assertEqual(negative, "-" + positive)
                self.assertEqual(struct.pack("<dd", float(positive), float(negative)), bits)

    def test_distant_neighbors_straddle_binary64_ties(self):
        cases = list(distant_midpoints())
        self.assertEqual(len(cases), 120)
        for i in range(0, len(cases), 3):
            group = cases[i:i + 3]
            low, tie, high = [struct.unpack("<QQ", bits)[0] for _, bits in group]
            self.assertEqual(high, low + 1)
            self.assertEqual(tie, low + (low & 1))
            for text, bits in group:
                self.assertEqual(struct.pack("<dd", *map(float, text[1:-1].split(","))), bits)

    def test_first_feature_order_and_sign(self):
        expected = struct.pack("<6d", -0.0, 0.1, 1e-10, 5e-324, 1, 2)
        self.assertEqual(polygon.reference(polygon.PROBE), expected)
        self.assertEqual(polygon.probe(expected), "preserved")
        self.assertEqual(polygon.probe(bytes(8) + expected[8:]), "positive")
        with self.assertRaises(ValueError):
            polygon.probe(expected[:-1])
        with self.assertRaises(ValueError):
            polygon.probe(expected[8:] + expected[:8])

    def test_numeric_pairs_only(self):
        for bad in [b"true", b"null", b'"1"', b"1e400", b"NaN", b"1,2"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                polygon.reference(polygon.PROBE.replace(b"0.1", bad))

    def test_same_canada_engines(self):
        for name, (path, mode) in coordinate_drivers().items():
            self.assertTrue(mode.endswith("coordinates"))
            peer = "document" if name == "rason" else name
            self.assertEqual(path, dom("serde-canada")[peer][0])

    def test_pair_forms_preserve_coordinates_and_isolate_the_changed_side(self):
        cases = dict(fixtures(dict(only="scans", suite="pairforms", seed=42)))
        base = cases["polygon/pair-fixed"]
        expected = precision_reference(base)
        self.assertEqual(len(cases), 9)
        self.assertEqual(len(expected), 8192 * 8)
        for name, data in cases.items():
            self.assertEqual(precision_reference(data), expected, name)
            self.assertEqual(polygon.reference(data), expected, name)
            if "space" not in name and "long" not in name:
                self.assertEqual(len(data), len(base))
        for kind, marker in (("exponent", b"e-6"), ("space", b" "), ("long", b"0" * 32)):
            for side in (0, 1):
                data = cases[f"polygon/pair-{kind}-{side}"]
                self.assertEqual(data.count(marker), 4096)
                first, second = data.split(b"[[[")[1].split(b"]")[0].split(b",")
                self.assertIn(marker, (first, second)[side])
                self.assertNotIn(marker, (first, second)[1 - side])

    def test_generated_peers_use_the_revision_fixtures_and_all_polygon_drivers(self):
        peers = coordinate_drivers("polygon")
        for suite in ("midpoints", "suffixes", "integers", "scale", "cutoffs", "compact", "blends", "widths", "pairforms"):
            cases = coordinate_cases(suite, 8259)
            scans = fixtures(dict(only="scans", suite=suite, seed=8259))
            reports = fixtures(dict(only=suite, seed=8259))
            for (name, data, drivers), scan, report in zip(cases, scans, reports, strict=True):
                self.assertEqual(drivers, peers)
                self.assertEqual((name, data), scan)
                self.assertEqual((name, data), report)

    def test_suffix_audit_rejects_mislabeled_seed_and_missing_peer(self):
        drivers = coordinate_drivers("suffixes")
        settings = dict(only="suffixes", seed=8259, cycles=1,
                        negative_zero=dict.fromkeys(drivers, "preserved"))
        report = dict(settings=settings, cases={})
        for name, data, group in coordinate_cases("suffixes", settings["seed"]):
            expected = polygon.reference(data)

            def sample(driver, data, count=0):
                return b"1000000" if count else expected

            with patch("run.invoke", side_effect=sample):
                case = measure(group, data, expected, len(group), 1, sample=sample)
            case.update(polygon.metadata(expected))
            report["cases"][name] = case
        audit(report)
        with patch.dict(settings, seed=42), self.assertRaisesRegex(ValueError, "input"):
            audit(report)
        del report["cases"]["polygon/dense-2048"]["measurements"]["simdjson"]
        with self.assertRaisesRegex(ValueError, "drivers"):
            audit(report)

    def test_stage_controls_do_not_enter_peer_rankings(self):
        stages = coordinate_drivers("stages")
        peers = coordinate_drivers("polygon")
        self.assertEqual(set(stages) & set(peers), {"rason", "indexed"})
        self.assertEqual(peers["indexed"], coordinate_drivers()["rason"])
        self.assertEqual(peers["rason"], stages["rason"])
        self.assertEqual(len(set(peers.values())), 7)
        with self.assertRaises(ValueError):
            coordinate_drivers("other")

    def test_stage_audit_uses_indexed_reference(self):
        drivers = coordinate_drivers("stages")
        expected = polygon.reference(polygon.PROBE)
        label = "stages/probe"

        def run(driver, data, count=0):
            return b"1000000" if count else expected

        def sample(driver, data, count):
            return b"2000000" if driver == drivers["indexed"] else b"1000000"

        with patch("run.invoke", side_effect=run):
            case = measure(drivers, polygon.PROBE, expected, len(drivers), 1,
                           sample=sample, reference="indexed")
        self.assertEqual(case["speedup"], 2.0)
        case.update(polygon.metadata(expected))
        settings = dict(only="stages", seed=42, cycles=1,
                        negative_zero=dict.fromkeys(drivers, "preserved"))
        report = dict(settings=settings, cases={label: case})
        with patch("report.coordinate_cases", return_value=[(label, polygon.PROBE, drivers)]):
            audit(report)
            case["speedup"] = 1.0
            with self.assertRaisesRegex(ValueError, "ratios"):
                audit(report)

    def test_signed_zero_change_fails_timed_fixture_check(self):
        expected = polygon.reference(polygon.PROBE)
        with patch("run.invoke", return_value=bytes(8) + expected[8:]):
            with self.assertRaisesRegex(ValueError, "disagrees"):
                measure(coordinate_drivers(), polygon.PROBE, expected, 6, 1)

    def test_audit_recomputes_binary64_metadata(self):
        label = "coordinates/probe"
        drivers = coordinate_drivers()
        data = polygon.PROBE
        expected = polygon.reference(data)

        def run(driver, data, count=0):
            return b"1000000" if count else expected

        with patch("run.invoke", side_effect=run):
            case = measure(drivers, data, expected, len(drivers), 1, sample=run)
        case.update(polygon.metadata(expected))
        settings = dict(only="coordinates", seed=42, cycles=1,
                        negative_zero=dict.fromkeys(drivers, "preserved"))
        report = dict(settings=settings, cases={label: case})
        with patch("report.coordinate_cases", return_value=[(label, data, drivers)]):
            audit(report)
            for key in ("components", "binary64_sha256"):
                original = case[key]
                case[key] = 0
                with self.assertRaisesRegex(ValueError, key):
                    audit(report)
                case[key] = original
