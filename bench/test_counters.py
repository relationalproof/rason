import unittest
from unittest.mock import patch

from counters import collect, counters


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
