import csv
import sys
import tempfile
import unittest
from array import array
from pathlib import Path
from struct import pack_into

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.priority.compare_s55_priority_variants import compare_variants
from scripts.priority.prove_s55_priority_lookup import (
    MAX16, MIN16, column_values, decode_table, integrate_step, integrate_trajectory,
    state_difference_count, state_difference_intervals, write_report,
)
from scripts.priority.replay_s55_priority_tables import (
    ROLES, TABLES, load_tables, lookup, scaled_step, select_state,
)


ROOT = Path(__file__).resolve().parents[1]
SWFL = ROOT / "bmw-ecu-archive/psdzdata/swe/swfl"


class PriorityFormalLookupTests(unittest.TestCase):
    def test_columns_match_lookup_at_knots_clamps_and_interpolation(self):
        for package in ("260a", "4911"):
            tables = load_tables(SWFL, package)
            for address in TABLES[True]:
                table = tables[address]
                for column in (0, 4, 9):
                    values = column_values(table, column)
                    for x in (-32768, 0, 599, 600, 606, 799, 800, 1199, 1200, 1401,
                              1598, 1600, 2001, 3599, 5200, 7000, 32767):
                        with self.subTest(package=package, address=address, column=column, x=x):
                            self.assertEqual(values[x - MIN16], lookup(table, x, column))
                    if column == 9:
                        self.assertEqual(values[1401 - MIN16], lookup(table, 1401, 255))

    def test_state_intervals_exact_even_with_inverted_thresholds(self):
        cases = ((100, 200, 110, 190), (200, 100, -100, 300),
                 (-32768, 32767, 32767, -32768), (0, 0, 0, 0),
                 (-10, -20, -10, 20))
        for low_a, high_a, low_b, high_b in cases:
            ranges = state_difference_intervals(low_a, high_a, low_b, high_b)
            for previous in range(MIN16, MAX16 + 1):
                different = select_state(previous, low_a, high_a) != select_state(
                    previous, low_b, high_b)
                self.assertEqual(different, any(lo <= previous <= hi for lo, hi in ranges))

    def test_state_counts_include_clamped_y_multiplicity(self):
        def columns(value):
            return [array("h", [value]) * 65536] * 10
        low, high, changed = columns(100), columns(200), columns(110)
        count, normalized_count, witness = state_difference_count(low, high, changed, high, (0, 9))
        self.assertEqual(count, 65536 * 10 * (1 + 247))
        self.assertEqual(normalized_count, 65536 * 10 * 2)
        self.assertEqual(witness, (MIN16, 0, 100, 2, 1))

    def test_integration_distinguishes_accumulator_and_bounded_output(self):
        self.assertEqual(integrate_step(0, 130, 0, MIN16, MAX16), (130, 130))
        self.assertEqual(integrate_step(0, 131, 0, MIN16, MAX16), (131, 131))
        self.assertEqual(integrate_step(0, 130, 0, MIN16, 120), (130, 120))
        self.assertEqual(integrate_step(0, 131, 0, MIN16, 120), (131, 120))
        self.assertEqual(integrate_step(32760, 10, 0, MIN16, MAX16), (32767, 32767))
        self.assertEqual(integrate_step(-32760, -10, 0, MIN16, MAX16), (-32768, -32768))
        self.assertEqual(integrate_step(0, 0, 0, 100, -100), (0, -100))
        with self.assertRaises(ValueError):
            integrate_step(0, 32768, 0, MIN16, MAX16)

    def test_clamped_comparison_does_not_erase_accumulator_difference(self):
        baseline = integrate_trajectory(0, [(130, 0, MIN16, 120), (0, 0, MIN16, 1000)])
        candidate = integrate_trajectory(0, [(131, 0, MIN16, 120), (0, 0, MIN16, 1000)])
        self.assertEqual(baseline, [(130, 120), (130, 130)])
        self.assertEqual(candidate, [(131, 120), (131, 131)])

    def test_rejects_unproven_axes_and_interpolation_overflow(self):
        table = bytearray(load_tables(SWFL, "4911")[TABLES[True][0]])
        table[15] = 3
        with self.assertRaisesRegex(ValueError, "byte knots"):
            decode_table(bytes(table))
        table = bytearray(load_tables(SWFL, "4911")[TABLES[True][0]])
        pack_into("<h", table, 24, -32768)
        pack_into("<h", table, 44, 32767)
        with self.assertRaisesRegex(ValueError, "overflow"):
            decode_table(bytes(table))

    def test_saved_reports_and_individual_witnesses(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            write_report(SWFL, output)
            saved = ROOT / "research/differences/s55-manual-csl-evidence/priority"
            for name in ("priority-formal-lookup.csv", "priority-formal-state.csv",
                         "priority-formal-step-witnesses.csv"):
                self.assertEqual((output / name).read_bytes(), (saved / name).read_bytes())
            with (output / "priority-formal-lookup.csv").open(newline="") as stream:
                lookups = list(csv.DictReader(stream))
            with (output / "priority-formal-state.csv").open(newline="") as stream:
                states = {row["candidate"]: row for row in csv.DictReader(stream)}
            with (output / "priority-formal-step-witnesses.csv").open(newline="") as stream:
                steps = {row["candidate"]: row for row in csv.DictReader(stream)}
        _, _, conflicts = compare_variants(SWFL)
        baseline, manual = (load_tables(SWFL, identifier) for identifier in ("4911", "260a"))
        addresses = dict(zip(ROLES, TABLES[True]))
        for conflict in conflicts:
            name, role = "cell-" + conflict["target"], conflict["role"]
            address, offset = addresses[role], int(conflict["object_offset"], 16)
            candidate = bytearray(baseline[address])
            candidate[offset:offset + 2] = manual[address][offset:offset + 2]
            row = next(row for row in lookups if row["candidate"] == name)
            x, y = int(row["witness_x"]), int(row["y_first"])
            self.assertEqual(lookup(baseline[address], x, y), int(row["baseline_value"]))
            self.assertEqual(lookup(candidate, x, y), int(row["candidate_value"]))
            self.assertNotEqual(row["baseline_value"], row["candidate_value"])
            if role in ("lower", "upper"):
                self.assertGreater(int(states[name]["differing_input_triples"]), 0)
                self.assertEqual(steps[name]["result"], "no same-state raw-step difference")
            else:
                witness = steps[name]
                self.assertEqual(witness["result"], "witness")
                x, y = int(witness["witness_x"]), int(witness["witness_y"])
                previous = int(witness["witness_previous"])
                thresholds = [lookup(baseline[a], x, y) for a in TABLES[True][:2]]
                self.assertEqual(select_state(previous, *thresholds), int(witness["shared_state"]))
                old, new = lookup(baseline[address], x, y), lookup(candidate, x, y)
                self.assertEqual((old, new), (int(witness["baseline_raw_step"]),
                                              int(witness["candidate_raw_step"])))
                self.assertNotEqual(scaled_step(old, 64, 16), scaled_step(new, 64, 16))
        self.assertEqual(len([name for name in states if name.startswith("tables-")]), 16)
        self.assertEqual(int(states["tables-CSL"]["differing_input_triples"]), 0)


if __name__ == "__main__":
    unittest.main()
