"""Harness regression tests. No binary, network or timing assumptions."""

import unittest
from unittest.mock import patch

from common import coordinates
from load_guard import LoadGuard, busy_cpus
from peers import differing_leaves, dom, typed
from run import canonical, measure


class PeersTest(unittest.TestCase):
    def test_float_checks_distinguish_rounding_and_preserve_big_ids(self):
        a = b'[-65.613616999999977,9007199254740993,true]'
        b = b'[-65.61361699999998,9007199254740993,true]'
        c = b'[-65.61361699999999,9007199254740992,1]'
        self.assertNotEqual(canonical(a), canonical(b))
        self.assertEqual(coordinates(a), coordinates(b))
        self.assertEqual(differing_leaves(coordinates(a), coordinates(c)), 3)

    def test_only_canada_uses_roundtrip_binary(self):
        self.assertNotEqual(dom("serde-canada")["serde"], dom("serde-twitter")["serde"])
        self.assertEqual(dom("cpp-twitter")["serde"][0], typed("owned")["serde"][0])
        self.assertNotIn("go", typed("borrowed"))

    def test_rotations_and_validation(self):
        order = []
        group = dict(rason="a", serde="b", simd="c")

        def sample(driver, data, count):
            order.append(driver)
            return b"1000000"

        def warmup(driver, data, count=0):
            return b"1000000" if count else b"[1.00]"

        with patch("run.invoke", side_effect=warmup):
            measure(group, b"[1]", {"canonical": coordinates(b"[1]")}, 3, 1,
                    normalize=coordinates, sample=sample)
            self.assertEqual("".join(order), "abcbcacab")
            with self.assertRaises(ValueError):
                measure(group, b"[2]", {"canonical": canonical(b"[2]")}, 3, 1, sample=sample)
            self.assertEqual(len(order), 9)

    @patch("load_guard.time.sleep")
    @patch("load_guard.busy_cpus", side_effect=[9, 12, 3, 4])
    @patch("load_guard.snapshot", side_effect=[(i, 0) for i in range(8)])
    @patch("load_guard.child_time", side_effect=[0, 1, 1, 2])
    @patch("load_guard.invoke", side_effect=[b"100", b"900"])
    def test_contention_retries_even_fast_samples(self, invoke, child_time, snapshot, busy, sleep):
        guard = LoadGuard(8)
        self.assertEqual(guard(None, b"data", 3), b"900")
        self.assertEqual(guard.retries, 1)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(invoke.call_count, 2)

    @patch("load_guard.time.sleep")
    @patch("load_guard.snapshot", side_effect=[(i, 0) for i in range(6)])
    @patch("load_guard.child_time", side_effect=[0, 0.5, 0.5, 1.5])
    @patch("load_guard.invoke", side_effect=[b"100", b"900"])
    def test_descheduled_process_on_quiet_host(self, invoke, cpu, snapshot, sleep):
        guard = LoadGuard(16)
        self.assertEqual(guard(None, b"data", 3), b"900")
        self.assertEqual(guard.retries, 1)

    @patch("load_guard.time.monotonic", side_effect=[100, 107])
    @patch("load_guard.snapshot", side_effect=[(1, 0), (2, 0)])
    @patch("load_guard.child_time", side_effect=[0, 0.5])
    @patch("load_guard.invoke", return_value=b"100")
    def test_retry_deadline_does_not_accept_contended_sample(self, invoke, cpu, snapshot, clock):
        with self.assertRaises(ValueError):
            LoadGuard(16, timeout=0)
        guard = LoadGuard(16, timeout=7)
        with self.assertRaisesRegex(TimeoutError, "7 seconds"):
            guard(None, b"data", 3)
        self.assertEqual(guard.retries, 1)
        invoke.assert_called_once()

    @patch("load_guard.os.sysconf", return_value=100)
    def test_busy_cpu_units(self, _):
        self.assertEqual(busy_cpus((100, 10), (100.5, 160)), 3)


if __name__ == "__main__":
    unittest.main()
