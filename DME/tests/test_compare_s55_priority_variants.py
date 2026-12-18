import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.priority.compare_s55_priority_variants import (
    VARIANTS, candidate_rows, combination_rows, compare_variants, write_reports,
)
from scripts.priority.replay_s55_priority_tables import TABLES, compare_objects, load_tables, lookup


class PriorityVariantComparisonTests(unittest.TestCase):
    def test_six_way_comparison_and_saved_tables(self):
        root = Path(__file__).resolve().parents[1]
        directory = root / "bmw-ecu-archive/psdzdata/swe/swfl"
        saved = root / "research/differences/s55-manual-csl-evidence"
        packages, objects, rows = compare_variants(directory)
        self.assertEqual((packages["38b0"]["gearbox"], packages["38b0"]["market"]),
                         ("DKG", "EU6"))
        self.assertEqual([obj["conflict_bytes"] for obj in objects], [11, 9, 10, 11])
        for obj in objects:
            self.assertEqual([obj[key] for key in VARIANTS], ["M", "M", "D", "D", "C", "C"])
        with (saved / "audit/csl-priority-evidence.csv").open(newline="") as stream:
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
            for name in ("priority-six-way-comparison.md", "priority-six-way-bytes.csv",
                         "priority-cell-candidates.csv", "priority-table-combinations.csv"):
                self.assertEqual((output / name).read_bytes(), (saved / "priority" / name).read_bytes())

    def test_candidate_cells_include_extra_high_bytes_and_hybrids(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
        _, _, conflicts = compare_variants(directory)
        rows = list(candidate_rows(directory, conflicts))
        self.assertEqual(len(rows), 41)
        self.assertEqual(
            {role: sum(row["extra_high_byte_changes"] for row in rows if row["role"] == role)
             for role in ("lower", "upper", "state1", "state2")},
            {"lower": 11, "upper": 0, "state1": 7, "state2": 2},
        )
        self.assertTrue(all(row["stock_lookup_at_knot"] == row["csl_cell"]
                            and row["complete_lookup_at_knot"] == row["manual_cell"]
                            for row in rows))
        example = next(row for row in rows if row["target"] == "0x801A66A2")
        self.assertEqual((example["manual_cell"], example["csl_cell"],
                          example["low_only_hybrid"]), (190, 280, 446))
        stock = load_tables(directory, "4911")[0x801A6658]
        offset = 0x801A66A2 - 0x801A6658
        complete = stock[:offset] + bytes.fromhex("BE00") + stock[offset + 2:]
        hybrid = stock[:offset] + bytes.fromhex("BE") + stock[offset + 1:]
        self.assertEqual([lookup(table, 2000, 5) for table in (stock, complete, hybrid)],
                         [319, 274, 402])
        self.assertTrue(all(row["candidate"].endswith("provisional only") for row in rows))

    def test_all_combinations_match_existing_replay_for_shared_scenarios(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
        rows = list(combination_rows(directory))
        self.assertEqual(len(rows), 5 * 16)
        csl, manual = (load_tables(directory, key) for key in ("4911", "260a"))
        for scenario in ("state2", "state3-boundary", "state1", "capped", "interpolated"):
            selected = [row for row in rows if row["scenario"] == scenario]
            self.assertEqual(len({tuple(row[role] for role in ("lower", "upper", "state1", "state2"))
                                  for row in selected}), 16)
            sample = selected[0]
            expected = {name: (low, high, state, step, output)
                        for name, low, high, state, step, output in compare_objects(
                            csl, manual, True, sample["axis1_raw"], sample["axis2_raw"],
                            sample["prior"], upper=sample["cap"])}
            for row in selected:
                replaced = [role for role in ("lower", "upper", "state1", "state2")
                            if row[role] == "260a"]
                name = "CSL" if not replaced else "all-four" if len(replaced) == 4 else (
                    replaced[0] if len(replaced) == 1 else None)
                if name:
                    self.assertEqual((row["lower_value"], row["upper_value"], row["state"],
                                      row["unit_gain_step"], row["simplified_published"]),
                                     expected[name])
