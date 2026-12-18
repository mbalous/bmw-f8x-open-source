import sys
import unittest
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.priority.replay_s55_priority_tables import (
    CLASSIFIER, TABLES, classifier_windows, classify_ratio, compare_objects, evidence_rows,
    load_tables, lookup, normalize_index, object_rows, path_rows, read_mapped, scaled_step,
    select_state, selector_bit, signed_source_to_code, update_control, update_enable_latch,
    write_evidence, dynamic_step_factor,
)
from scripts.swfl.compare_s55_swfl import package_layout


class PriorityTableReplayTest(unittest.TestCase):
    def test_dynamic_factor_guards_mode_and_clamp(self):
        for state in (1, 2, 3):
            mask = 1 << (state - 1)
            self.assertEqual(dynamic_step_factor(False, mask, state, 3, 255, 255, 1), 16)
            self.assertEqual(dynamic_step_factor(True, 0, state, 3, 255, 255, 1), 16)
            self.assertEqual(dynamic_step_factor(True, mask, state, 3, 128, 32, 64), 32)
            self.assertEqual(dynamic_step_factor(True, mask, state, 2, 128, 32, 64), 64)
            self.assertEqual(dynamic_step_factor(True, mask, state, 3, 255, 255, 1), 255)
            self.assertEqual(dynamic_step_factor(True, mask, state, 3, 0, 255, 1), 0)
        with self.assertRaises(ValueError):
            dynamic_step_factor(True, 7, 0, 3, 1, 1, 1)

    def test_selector_stock_domain_and_lower_brackets(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
        rows = list(path_rows(directory))
        self.assertEqual([row["enable_mask"] for row in rows],
                         ["0x1843"] * 2 + ["0x1B53"] * 4)
        binary, _, spans = package_layout(directory, "260a")
        curve = read_mapped(binary, spans, 0x801A72E2, 18)
        table = read_mapped(binary, spans, 0x801A53B8, 36)
        for value in range(65536):
            self.assertEqual(selector_bit(curve, table, 0, 0, 255, value), 0)
            self.assertEqual(selector_bit(curve, table, 1, 0, 255, value), 1)
        changed_curve = curve[:10] + b"\x01" * 7 + b"\0"
        self.assertEqual(selector_bit(changed_curve, table, 1, 0, 6, 0), 1)
        self.assertEqual(selector_bit(changed_curve, table, 1, 0, 7, 0), 0)
        changed_table = table[:25] + b"\x01" + table[26:]
        self.assertEqual(selector_bit(curve, changed_table, 0, 0, 0, 0x10FF), 0)
        self.assertEqual(selector_bit(curve, changed_table, 0, 0, 0, 0x1100), 1)
        with self.assertRaises(ValueError):
            selector_bit(curve, table, 0, 0, 256, 0)
        with self.assertRaises(ValueError):
            selector_bit(curve, table, 0, 0, 0, 65536)
        with self.assertRaises(ValueError):
            selector_bit(curve, table, 0, 0, 0, -1)

    def test_enable_latch_reset_priority_hold_and_unsaturated_difference(self):
        self.assertEqual(update_enable_latch(255, 0, 32, 8, 0, 0, 0), (0, False))
        self.assertEqual(update_enable_latch(1, 10, 32, 0, 9, 0, 10), (0, False))
        self.assertEqual(update_enable_latch(0, 10, 0, 0, 10, 0, 10), (1, True))
        self.assertEqual(update_enable_latch(0, 2, 32, 0, 10, 0, 10), (1, True))
        self.assertEqual(update_enable_latch(0, 2, 0, 8, -32768, 32767, 32767),
                         (1, True))
        self.assertEqual(update_enable_latch(255, 2, 0, 0, 10, 0, 10), (255, True))
        self.assertEqual(update_enable_latch(0, 2, 0, 0, 10, 0, 10), (0, False))
        self.assertEqual(update_enable_latch(1, 10, 0, 0, 32767, -32768, 32767),
                         (1, True))
        self.assertEqual(update_enable_latch(1, 10, 0, 0, -32768, 32767, -32768),
                         (0, False))
        with self.assertRaises(ValueError):
            update_enable_latch(256, 2, 0, 0, 0, 0, 0)
        with self.assertRaises(ValueError):
            update_enable_latch(1, 2, 0, 0, 32768, 0, 0)

    def test_signed_conversion_normalization_boundaries_and_mask_wrap(self):
        self.assertEqual([signed_source_to_code(x) for x in (0, 7, 8, 127, 128, 200, 255)],
                         [0, 7, 8, 127, 200, 200, 200])
        self.assertEqual([normalize_index(x, 0, 8) for x in (7, 8, 9, 199, 200, 255)],
                         [7, 8, 8, 8, 9, 9])
        for mode in range(256):
            self.assertEqual(normalize_index(7, mode, 8), 0 if mode % 64 == 3 else 7)
            self.assertEqual(normalize_index(200, mode, 8), 9)
        self.assertEqual(normalize_index(5, 0, 1), 0)
        self.assertEqual(normalize_index(5, 0, 0, (5, 7)), 7)
        self.assertEqual(normalize_index(200, 3, 8, (9, 6)), 6)
        for value in (-1, 256):
            with self.assertRaises(ValueError):
                signed_source_to_code(value)
            with self.assertRaises(ValueError):
                normalize_index(value, 0, 8)

    def test_manual_classifier_zero_shared_endpoints_and_fallback(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
        binary, _, spans = package_layout(directory, "260a")
        record = read_mapped(binary, spans, CLASSIFIER, 0x66)
        windows = classifier_windows(record)
        self.assertEqual(windows, ((9600, 25600), (6592, 9600), (4864, 6592),
                                   (4032, 4864), (3328, 4032), (128, 3328), (0, 0)))
        def classify(ratio, previous=0, numerator=1120, force_one=False):
            return classify_ratio(ratio, previous, windows, numerator, 1120, force_one)
        self.assertEqual(classify(0), 7)
        self.assertEqual(classify(9600), 1)
        self.assertEqual(classify(9600, 2), 2)
        self.assertEqual(classify(9601, 2), 1)
        self.assertEqual(classify(128), 6)
        self.assertEqual(classify(127), 0)
        self.assertEqual(classify(25600), 1)
        self.assertEqual(classify(25601, numerator=1119), 3)
        self.assertEqual(classify(25601, force_one=True), 1)
        dkg_windows = ((10752, 25600), (7040, 10752), (5504, 7040), (4352, 5504),
                       (3712, 4352), (3072, 3712), (128, 3072))
        for package in ("260b", "38a8", "38aa", "260c", "260d",
                        "38ac", "38ae", "4911", "4913"):
            binary, _, spans = package_layout(directory, package)
            actual = read_mapped(binary, spans, CLASSIFIER, 0x66)
            if package in ("38a8", "260c", "38ac"):
                self.assertEqual(actual, record)
            else:
                self.assertEqual(classifier_windows(actual), dkg_windows)

    def test_reports_cover_complete_source_domain_and_all_objects(self):
        root = Path(__file__).resolve().parents[1]
        directory = root / "bmw-ecu-archive/psdzdata/swe/swfl"
        rows = list(evidence_rows(directory))
        for package in ("260a", "260b", "38a8", "38aa", "260c", "260d",
                        "38ac", "38ae", "4911", "4913"):
            for mode, condition in ((0, "mode_low6!=3"), (3, "mode_low6=3")):
                covered = {}
                for row in rows:
                    if (row["package"], row["producer"], row["condition"]) != (
                            package, "signed-source-domain", condition):
                        continue
                    for raw in range(row["source_first"], row["source_last"] + 1):
                        self.assertNotIn(raw, covered)
                        covered[raw] = row["output_index"]
                self.assertEqual(covered, {
                    raw: normalize_index(signed_source_to_code(raw), mode, 8) for raw in range(256)
                })
        objects = list(object_rows(directory))
        self.assertEqual({int(row["address"], 16) for row in objects},
                         {address for addresses in TABLES.values() for address in addresses})
        self.assertEqual([row["changed_cells"] for row in objects],
                         [0, 0, 4, 2, 60, 15, 27, 28])
        self.assertEqual(sum(row["disposition"] == "CSL-retention candidate" for row in objects), 2)
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            write_evidence(directory, output)
            saved = root / "research/differences/s55-manual-csl-evidence/priority"
            for name in ("priority-index-reachability.csv", "priority-object-decisions.csv",
                         "priority-path-predicates.csv"):
                self.assertEqual((output / name).read_bytes(), (saved / name).read_bytes())

    def test_exact_knots_and_signed_interpolation_on_stock(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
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

    def test_state1_low_byte_conflicts_are_not_complete_cells(self):
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
        manual, dkg, csl = (load_tables(directory, package)[0x801A6658]
                            for package in ("260a", "260b", "4911"))
        offsets = [offset for offset in range(24, 144, 2)
                   if len({table[offset] for table in (manual, dkg, csl)}) == 3]
        self.assertEqual(len(offsets), 10)
        unequal_high = [offset for offset in offsets if manual[offset + 1] != csl[offset + 1]]
        self.assertEqual(len(unequal_high), 7)
        offset = 0x801A66A2 - 0x801A6658
        self.assertIn(offset, unequal_high)
        self.assertEqual(unpack_from("<h", manual, offset)[0], 190)
        self.assertEqual(unpack_from("<h", csl, offset)[0], 280)
        mixed = manual[offset] | csl[offset + 1] << 8
        self.assertEqual(mixed, 446)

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
        directory = Path(__file__).resolve().parents[1] / "bmw-ecu-archive/psdzdata/swe/swfl"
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
