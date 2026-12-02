import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from replay_s55_priority_tables import (
    TABLES, compare_objects, load_tables, lookup, scaled_step, select_state, update_control,
)


class PriorityTableReplayTest(unittest.TestCase):
    def test_exact_knots_and_signed_interpolation_on_stock(self):
        directory = Path(__file__).resolve().parents[1] / "bmw/swe/swfl"
        expected = {
            "260a": (167, 346, 150, 130, 156),
            "260b": (17, 346, 140, 70, 11),
            "4911": (-93, 346, 120, 90, -89),
        }
        for identifier, values in expected.items():
            with self.subTest(identifier=identifier):
                tables = load_tables(directory, identifier)
                enabled = [lookup(tables[a], 1200, 6) for a in TABLES[True]]
                self.assertEqual((*enabled, lookup(tables[TABLES[True][0]], 1400, 5)), values)
                self.assertEqual(
                    [lookup(tables[a], 1200, 6) for a in TABLES[False]],
                    [167, 346, 150, 75],
                )

    def test_threshold_equality_priority_and_reset_order(self):
        self.assertEqual([select_state(x, 100, 200) for x in (99, 100, 101, 199, 200, 201)],
                         [1, 2, 2, 2, 3, 3])
        self.assertEqual(select_state(150, 200, 100), 1)
        self.assertEqual(update_control((210, 999), 1, (100, 200), 15, 0, 1000, 0,
                                        reset=50), (3, 65, 65, 65))
        self.assertEqual(update_control((210, 999), 2, (100, 200), 15, 0, 1000, 0,
                                        enabled=False), (2, 1000, 1000, None))

    def test_saturation_and_limit_mask_step_difference(self):
        self.assertEqual(scaled_step(-65, 1, 16), -1)
        self.assertEqual(scaled_step(32767, 255, 255), 32767)
        results = [update_control((100, 100), 1, (90, 400), step, 0, 120, 0)
                   for step in (70, 90)]
        self.assertEqual(results, [(2, 170, 120, 120), (2, 190, 120, 120)])

    def test_comparison_isolates_whole_objects_and_preserves_unselected_branch(self):
        directory = Path(__file__).resolve().parents[1] / "bmw/swe/swfl"
        csl, manual = (load_tables(directory, identifier) for identifier in ("4911", "260a"))

        def cases(bit, prior, **kwargs):
            return {name: (state, step, output) for name, _, _, state, step, output
                    in compare_objects(csl, manual, bit, 1600, 5, prior, **kwargs)}

        active = cases(True, 100)
        self.assertEqual(active["CSL"], (2, 105, 205))
        self.assertEqual(active["lower"], (1, 280, 380))
        self.assertEqual(active["state2"], (2, 165, 265))
        self.assertEqual(active["all-four"], (1, 190, 290))
        self.assertEqual(cases(True, -200)["state1"][:2], (1, 190))
        self.assertEqual(cases(True, 330)["upper"], (3, None, None))
        self.assertEqual({case[2] for case in cases(True, 100, upper=120).values()}, {120})
        self.assertEqual(set(cases(False, 100).values()), {(1, 140, 240)})
        self.assertEqual(set(cases(True, 100, enabled=False).values()), {(None, None, None)})
