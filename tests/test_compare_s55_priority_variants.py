import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from compare_s55_priority_variants import VARIANTS, compare_variants, write_reports
from replay_s55_priority_tables import TABLES


class PriorityVariantComparisonTests(unittest.TestCase):
    def test_six_way_comparison_and_saved_tables(self):
        root = Path(__file__).resolve().parents[1]
        directory = root / "bmw/swe/swfl"
        saved = root / "research/differences/s55-manual-csl-evidence"
        packages, objects, rows = compare_variants(directory)
        self.assertEqual((packages["38b0"]["gearbox"], packages["38b0"]["market"]),
                         ("DKG", "EU6"))
        self.assertEqual([obj["conflict_bytes"] for obj in objects], [11, 9, 10, 11])
        for obj in objects:
            self.assertEqual([obj[key] for key in VARIANTS], ["M", "M", "D", "D", "C", "C"])
        with (saved / "csl-priority-evidence.csv").open(newline="") as stream:
            ledger = {int(row["target"], 16): row for row in csv.DictReader(stream)
                      if int(row["object_header"], 16) in TABLES[True]}
        self.assertEqual({int(row["target"], 16) for row in rows}, set(ledger))
        for row in rows:
            self.assertEqual([row[f"{key}_group"] for key in VARIANTS],
                             ["M", "M", "D", "D", "C", "C"])
            for key in tuple(VARIANTS)[:-1]:
                self.assertEqual(row[f"{key}_byte"].lower(),
                                 ledger[int(row["target"], 16)][key])
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            write_reports(directory, output)
            for name in ("priority-six-way-comparison.md", "priority-six-way-bytes.csv"):
                self.assertEqual((output / name).read_bytes(), (saved / name).read_bytes())
