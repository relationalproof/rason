"""Check the bitwise reference and archived coordinate comparisons offline."""

import struct
import unittest
from unittest.mock import patch

import polygon
from peers import coordinate_drivers, dom
from report import audit
from run import measure


class PolygonTest(unittest.TestCase):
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
