import hashlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

import polygon
from counters import COLUMNS, audit, collect, counters, workloads


class CounterTest(unittest.TestCase):
    def test_event_order_and_non_counter_lines(self):
        self.assertEqual(counters("# perf output\n456,,branches:u,1234,100.00,,\n"
                                  "1234,,instructions:u,1234,100.00,,\n"), (1234, 456))

    def test_rejects_partial_counts(self):
        row = "1234,,instructions:u,1234,100.00,,\n"
        other = "456,,branches:u,1234,100.00,,\n"
        for data in [row, row * 2 + other, row + other.replace("100.00", "97.00"),
                     row + other.replace("456", "<not supported>"), row + other.replace("456", "0")]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                counters(data)

    @patch("counters.subprocess.run")
    @patch("counters.invoke", return_value=b"bad")
    def test_disagreement_stops_before_perf(self, invoke, run):
        with self.assertRaisesRegex(ValueError, "disagrees"):
            collect(("unused", "polygon"), b"{}", b"good", 0, 1)
        run.assert_not_called()

    @patch("counters.fraction_inputs", return_value=[("width-4", polygon.PROBE)])
    def test_tail_counters_require_two_revisions(self, source):
        with self.assertRaises(ValueError):
            list(workloads(None, 42, tails=True))
        [(label, data, drivers)] = workloads(Path("old"), 42, tails=True)
        source.assert_called_once_with(42, tails=True)
        self.assertEqual((label, data), ("polygon/width-4", polygon.PROBE))
        self.assertEqual(set(drivers), {"rason", "before"})

    def test_archive_integrity(self):
        data = polygon.PROBE
        hashes = [hashlib.sha256(x).hexdigest() for x in (data, polygon.reference(data))]
        header = ",".join(COLUMNS) + "\n"
        row = ",".join(["sample", "rason", "5", "120", "a" * 64, *hashes, "123", "45"]) + "\n"
        other = row.replace("rason", "indexed")
        cases = [("sample", data, {"rason": ("exe", "a"), "indexed": ("exe", "b")})]
        with patch("counters.workloads", return_value=cases):
            audit(io.StringIO(header + row + other), 42)
            for broken in ["", row, other + other, other.replace("120,", "12,", 1),
                           other.replace("a" * 64, "b" * 64), other.replace("123,", "0,"),
                           other.replace(hashes[0], "a" * 64), other.replace(hashes[1], "b" * 64),
                           other + other.replace("indexed", "extra")]:
                with self.subTest(broken=broken), self.assertRaises(ValueError):
                    audit(io.StringIO(header + row + broken), 42)
