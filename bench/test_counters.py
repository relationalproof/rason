import csv
import hashlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import polygon
from scans import POLYGON_SUITES
from counters import (COLUMNS, PAIRED, PAIRED_COLUMNS, ROTATED_COLUMNS, WITH_MISSES,
                      audit, collect, counters, order, paired_cycles, pool_lines, pool_pairs,
                      rotation_lines, workloads)


class CounterTest(unittest.TestCase):
    def test_event_order_and_non_counter_lines(self):
        self.assertEqual(counters("# perf output\n456,,branches:u,1234,100.00,,\n"
                                  "1234,,instructions:u,1234,100.00,,\n"), (1234, 456))

    def test_optional_branch_misses(self):
        base = "1234,,instructions:u,1234,100.00,,\n456,,branches:u,1234,100.00,,\n"
        for n in [0, 7, 456]:
            self.assertEqual(counters(base + f"{n},,branch-misses:u,1234,100.00,,\n", WITH_MISSES),
                             (1234, 456, n))
        for extra in ["", "-1,,branch-misses:u,1234,100.00,,", "457,,branch-misses:u,1234,100.00,,"]:
            with self.assertRaises(ValueError):
                counters(base + extra, WITH_MISSES)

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

    @patch("counters.scan_cases", return_value=[("polygon/sample", polygon.PROBE)])
    def test_polygon_controls_only_compare_revisions(self, source):
        for suite in POLYGON_SUITES:
            with self.subTest(suite=suite):
                with self.assertRaises(ValueError):
                    list(workloads(None, 42, suite=suite))
                [(label, data, drivers)] = workloads(Path("old"), 42, suite=suite)
                source.assert_called_once_with(42, suite=suite)
                source.reset_mock()
                self.assertEqual((label, data), ("polygon/sample", polygon.PROBE))
                self.assertEqual(set(drivers), {"rason", "before"})
        with self.assertRaises(ValueError):
            list(workloads(Path("old"), 42, suite="strings"))

    @patch("counters.coordinate_cases", return_value=[])
    def test_dense_rotations_reuse_peer_workloads(self, cases):
        self.assertEqual(list(workloads(None, 8259, suite="suffixes", rotate=True)), [])
        cases.assert_called_once_with("suffixes", 8259)
        for old, suite in [(Path("old"), "suffixes"), (None, "tails")]:
            with self.assertRaises(ValueError):
                list(workloads(old, 42, suite=suite, rotate=True))

    @patch("counters.scan_cases", return_value=[("polygon/sample", polygon.PROBE)])
    def test_saved_candidate_is_only_for_revision_comparisons(self, _):
        old, new = Path("old"), Path("new")
        [(_, _, drivers)] = workloads(old, 42, candidate=new)
        self.assertEqual(drivers, {"before": (old.resolve(), "polygon"), "rason": (new.resolve(), "polygon")})
        with self.assertRaisesRegex(ValueError, "baseline"):
            list(workloads(None, 42, candidate=new))

    def test_counter_suites_are_mutually_exclusive(self):
        from counters import main
        with patch("sys.argv", ["counters.py", "--before", "old", "--precision", "--signs"]), \
                patch("sys.stderr", new_callable=io.StringIO) as errors:
            with self.assertRaises(SystemExit):
                main()
            self.assertIn("not allowed with argument", errors.getvalue())

    def test_paired_cycles_require_valid_counts(self):
        base = ("100,,instructions:u,1,100.00,,\n50,,branches:u,1,100.00,,\n"
                "0,,branch-misses:u,1,100.00,,\n")
        self.assertEqual(counters(base + "42,,cycles:u,1,100.00,,", PAIRED), (100, 50, 0, 42))
        for last in ["", "0,,cycles:u,1,100.00,,", "1,,cycles:u,1,99.00,,"]:
            with self.assertRaises(ValueError):
                counters(base + last, PAIRED)

    def test_paired_changes_use_each_baseline_and_follow_driver_order(self):
        # Equal medians of raw counts can conceal large changes within pairs.
        old = [{"cycles_u": n} for n in (100, 200, 100, 200)]
        new = [{"cycles_u": n} for n in (200, 100, 200, 100)]
        self.assertEqual(paired_cycles({"before": old, "rason": new}), (0.25, 1, -0.5))
        self.assertEqual(paired_cycles({"rason": new, "before": old}), (0.25, -0.5, 1))
        with self.assertRaisesRegex(ValueError, "paired counters"):
            audit(io.StringIO(), 42, by_order=True)

    def test_paired_archive_requires_balanced_order(self):
        data = polygon.PROBE
        hashes = [hashlib.sha256(x).hexdigest() for x in (data, polygon.reference(data))]
        header = ",".join(PAIRED_COLUMNS) + "\n"

        def line(engine, pair, cycles):
            digest = ("a" if engine == "before" else "b") * 64
            return ",".join(["sample", engine, "5", "120", digest, *hashes, "123", "45",
                             "0", str(cycles), str(pair)]) + "\n"

        a, b = line("before", 1, 100), line("rason", 1, 50)
        c, d = line("rason", 2, 100), line("before", 2, 100)
        cases = [("sample", data, {"before": ("old", "a"), "rason": ("new", "b")})]
        with patch("counters.workloads", return_value=cases):
            result = audit(io.StringIO(header + a + b + c + d), 42, pairs=2)
            self.assertEqual(result["sample"], ([0, 0, None, -0.25], 1))
            split = audit(io.StringIO(header + a + b + c + d), 42, pairs=2, by_order=True)
            self.assertEqual(split["sample"], (-0.25, -0.5, 0))
            for rows in [a + b, a + b + d + c, a + b + c + c, a + b + c + line("before", 2, 0),
                         a + b + c + d.replace("a" * 64, "f" * 64)]:
                with self.assertRaises(ValueError):
                    audit(io.StringIO(header + rows), 42, pairs=2)

    def test_pool_uses_individual_pairs_and_preserves_run_order(self):
        with TemporaryDirectory() as tmp:
            first, last = Path(tmp) / "first.csv", Path(tmp) / "last.csv"

            def save(path, cpu, counts):
                hashes = [hashlib.sha256(x).hexdigest() for x in (polygon.PROBE, polygon.reference(polygon.PROBE))]
                with path.open("w", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(PAIRED_COLUMNS)
                    schedule = order(["before", "rason"], 2)
                    for (pair, name), count in zip(schedule, counts, strict=True):
                        binary = ("a" if name == "before" else "b") * 64
                        writer.writerow(["sample", name, cpu, 120, binary, *hashes, count, 10, 0, count, pair])

            save(first, 2, [100, 10, 80, 100])
            save(last, 3, [200, 180, 400, 200])
            archives = [(42, first), (8259, last)]
            cases = [("sample", polygon.PROBE, {"before": ("old", "a"), "rason": ("new", "b")})]
            with patch("counters.workloads", return_value=cases):
                groups = pool_pairs(archives, suite="tails", pairs=2)
                self.assertEqual(list(pool_lines(groups))[1].split(),
                                 ["sample", "-15.00%", "-15.00%", "-50.00%", "+40.00%", "3/4"])
                with self.assertRaisesRegex(ValueError, "duplicate seed"):
                    pool_pairs(archives * 2, suite="tails", pairs=2)
                with self.assertRaisesRegex(ValueError, "even number"):
                    pool_pairs(archives, suite="tails", pairs=3)
                text = last.read_text()
                for a, b in [("b" * 64, "c" * 64), (",120,", ",121,")]:
                    last.write_text(text.replace(a, b))
                    with self.assertRaisesRegex(ValueError, "binaries or iterations"):
                        pool_pairs(archives, suite="tails", pairs=2)
                last.write_text(text.replace(",400,", ",0,"))
                with self.assertRaisesRegex(ValueError, "invalid counts"):
                    pool_pairs(archives, suite="tails", pairs=2)

    def test_pool_cli_rejects_incompatible_modes(self):
        from counters import main
        for args in [[], ["--pairs", "2", "--audit", "other"], ["--pairs", "2", "--rotate"],
                     ["--pairs", "2", "--before", "old"], ["--pairs", "2", "--by-order"]]:
            with patch("sys.argv", ["counters.py", "--pool", "42", "sample", *args]), \
                    patch("sys.stderr", new_callable=io.StringIO) as errors:
                with self.assertRaises(SystemExit):
                    main()
                self.assertIn("--pool requires", errors.getvalue())

    def test_rotation_ratios_use_direct_in_the_same_document(self):
        peer = (3000, 400, 0, 180)
        lines = list(rotation_lines({
            "a": {"serde": peer, "rason": (1000, 200, 0, 90)},
            "b": {"rason": (2000, 250, 0, 40), "serde": peer},
        }))
        self.assertEqual(lines[1].split(), ["a/serde", "3,000", "400", "0", "180", "3.00×", "2.00×"])
        self.assertEqual(lines[2].split()[-2:], ["1.00×", "1.00×"])
        self.assertEqual(lines[4].split()[-2:], ["1.50×", "4.50×"])

    def test_peer_rotation_checks_positions_and_medians(self):
        drivers = {"rason": ("exe", "a"), "indexed": ("exe", "b"), "serde": ("peer", "c")}
        schedule = list(order(drivers, 0, rotate=True))
        self.assertEqual(schedule, [(1, "rason"), (1, "indexed"), (1, "serde"),
                                    (2, "indexed"), (2, "serde"), (2, "rason"),
                                    (3, "serde"), (3, "rason"), (3, "indexed")])
        hashes = [hashlib.sha256(x).hexdigest() for x in (polygon.PROBE, polygon.reference(polygon.PROBE))]
        header = ",".join(ROTATED_COLUMNS) + "\n"
        rows = [",".join(["sample", name, "2", "60", "a" * 64, *hashes, "101", "46",
                          "1", str(100 // n), str(n)]) + "\n" for n, name in schedule]
        cases = [("sample", polygon.PROBE, drivers)]
        with patch("counters.workloads", return_value=cases):
            source = header + "".join(rows)
            result = audit(io.StringIO(source), 42, rotate=True)
            self.assertEqual(result["sample"], dict.fromkeys(drivers, (101, 46, 1, 50)))
            for bad in [rows[:-1], rows[1:] + rows[:1], rows + [rows[0]],
                        [rows[0].replace(",100,", ",0,")] + rows[1:]]:
                with self.assertRaises(ValueError):
                    audit(io.StringIO(header + "".join(bad)), 42, rotate=True)
            for options in [{}, {"pairs": 2}, {"suite": "tails"}]:
                with self.assertRaises(ValueError):
                    audit(io.StringIO(source), 42, rotate=bool(options), **options)

    def test_archive_integrity(self):
        data = polygon.PROBE
        hashes = [hashlib.sha256(x).hexdigest() for x in (data, polygon.reference(data))]
        header = ",".join(COLUMNS) + "\n"
        row = ",".join(["sample", "rason", "5", "120", "a" * 64, *hashes, "123", "45"]) + "\n"
        other = row.replace("rason", "indexed")
        cases = [("sample", data, {"rason": ("exe", "a"), "indexed": ("exe", "b")})]
        with patch("counters.workloads", return_value=cases):
            audit(io.StringIO(header + row + other), 42)
            extended = header.rstrip() + ",branch_misses_u\n"
            extended += "".join(x.rstrip() + ",3\n" for x in [row, other])
            audit(io.StringIO(extended), 42)
            with self.assertRaises(ValueError):
                audit(io.StringIO(extended.replace(",3\n", ",46\n")), 42)
            for broken in ["", row, other + other, other.replace("120,", "12,", 1),
                           other.replace("a" * 64, "b" * 64), other.replace("123,", "0,"),
                           other.replace(hashes[0], "a" * 64), other.replace(hashes[1], "b" * 64),
                           other + other.replace("indexed", "extra")]:
                with self.subTest(broken=broken), self.assertRaises(ValueError):
                    audit(io.StringIO(header + row + broken), 42)
