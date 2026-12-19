import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

from report import main, run_labels


class ReportTest(unittest.TestCase):
    def test_cpu_labels_only_when_needed(self):
        reports = [{"settings": {"cpu": cpu, "seed": 42}} for cpu in (8, 5)]
        self.assertEqual(run_labels(reports[:1]), ["seed 42"])
        self.assertEqual(run_labels(reports), ["CPU 8 seed 42", "CPU 5 seed 42"])

    @patch("sys.argv", ["report.py", "example.json"])
    @patch("report.audit")
    def test_ties_are_excluded_from_wins(self, _):
        rows = {"rason": {"iterations": 2, "ns": [20, 20, 20], "ns_doc": 10},
                "serde": {"iterations": 1, "ns": [5, 10, 15], "ns_doc": 10}}
        report = {"settings": {"only": "polygon", "seed": 42},
                  "cases": {"fixture": {"measurements": rows}}}
        with patch.object(Path, "read_text", return_value=json.dumps(report)), redirect_stdout(io.StringIO()) as out:
            main()
        self.assertEqual(out.getvalue().split()[-2:], ["1/3", "0/3"])
