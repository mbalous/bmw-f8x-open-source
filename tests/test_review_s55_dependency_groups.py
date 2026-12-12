import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.transfer.review_s55_dependency_groups import EVIDENCE, ROOT


class DependencyGroupReviewTests(unittest.TestCase):
    def test_stock_review_reproduces_storage_and_downstream_witnesses(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "review.json"
            subprocess.run([sys.executable, str(ROOT / "scripts/transfer/review_s55_dependency_groups.py"),
                            "--output", str(out)], check=True, capture_output=True)
            self.assertEqual(out.read_bytes(), (EVIDENCE / "dependency-group-review.json").read_bytes())
            report = json.loads(out.read_bytes())

        self.assertEqual(report["transfer_allowlist"], [])
        groups = report["groups"]
        self.assertEqual({group: data["decision"] for group, data in groups.items()}, {
            "torque-request-and-load": "retain-260a",
            "boost-offset-and-regulator": "blocked",
            "ignition-and-protection": "retain-260a",
            "cooling-target-and-selection": "retain-260a",
            "startup-fuel-catalyst-and-obd": "retain-260a",
        })
        self.assertEqual(len(groups["torque-request-and-load"]["mixed_request_objects"]), 6)
        rows = {row["start"]: row for group in groups.values() for row in group["tables"]}
        self.assertEqual(rows["0x801A7BEE"]["end_exclusive"], "0x801A7D02")
        self.assertEqual(rows["0x801A2312"]["changed_bytes"], 0)
        self.assertEqual(rows["0x801AFA84"]["common_raw_knots"], 300)
        self.assertEqual(rows["0x801AFA84"]["changed_at_common_raw_knots"], 20)
        self.assertIsNone(rows["0x8019A5CE"]["common_raw_knots"])
        cooling = groups["cooling-target-and-selection"]["offline_closure"]
        self.assertEqual(cooling["code3_lookup_domain"],
                         {"inputs": 65536, "changed": 32766, "first_changed": 1, "last_changed": 32767})
        self.assertEqual(cooling["transition"]["invocations_to_commit_pending_4"], 6)
        self.assertEqual(cooling["transition"]["mapped_code_after_commit"], 3)
        reader = cooling["scheduled_reader"]
        self.assertEqual(reader["code3"]["targets"], [9500, 8500])
        self.assertEqual(reader["code3"]["errors"], [500, 1500])
        self.assertEqual(reader["code3"]["updated_q16_state"], [500000, 1500000])
        self.assertEqual(reader["code3"]["filtered_errors"], [7, 22])
        self.assertEqual(reader["code3"]["accumulator_lookup_operands"], [100, 200])
        self.assertEqual(reader["code4_control"]["filtered_errors"], [30, 30])
        self.assertEqual(reader["code4_control"]["targets"], [8000, 8000])
        self.assertEqual(cooling["other_target_writers"]["adjacent_call_substitutes_stock_halfword"], 11000)
        sched = cooling["other_target_writers"]["scheduler_partition"]
        self.assertEqual(sched["mode_gate"], "D0000ACC.bit0 == 1 && D0000A25.bit0 == 0")
        self.assertIn("0x8036C582", sched["normal_task"])
        self.assertIn("0x8036C562", sched["alternate_task"])
        self.assertIn("0x8036C104", sched["startup_seeder_task"])
        self.assertEqual(sched["normal_c59b_consumers"], ["0x8022C402", "0x802429D6"])
        delayed = {row["phase"]: row for row in cooling["bounded_delayed_reads"]["phases"]}
        self.assertEqual(delayed["first_code3_read"]["filtered_errors"], [-7, 7])
        self.assertEqual(delayed["fixed_overwrite"]["errors"], [-1000, -1000])
        self.assertEqual(delayed["fixed_overwrite"]["filtered_errors"], [-14, 14])
        self.assertEqual(delayed["selector_reset"]["targets"], [13000, 13000])
        self.assertEqual(delayed["selector_reset"]["filtered_errors"], [-60, -31])
        exit_path = cooling["normal_exit"]
        self.assertEqual(exit_path["adjacent_source_values"], [113, 114])
        self.assertEqual(exit_path["adjacent_scaled_inputs"], [367, 375])
        self.assertEqual(exit_path["invocations_to_commit"], 6)
        self.assertEqual(exit_path["first_post_commit_read"], {
            "targets": [8000, 8000], "errors": [2000, 2000], "filtered_errors": [140, 210],
        })
        self.assertEqual(exit_path["ramp_reads"][2]["targets"], [9500, 8500])
        self.assertEqual(exit_path["ramp_reads"][2]["publication"], [8000, 8000])
        protection = cooling["protection_witnesses"]
        self.assertEqual(protection["second_code3_read"]["published"], [40, 51])
        self.assertEqual(protection["post_exit"]["published"], [81, 88])
        self.assertEqual(protection["competing_c59f_200"]["published"], [187, 187])
        self.assertEqual(protection["supplied_raw6_control"]["published"], [233, 233])
        compatibility = groups["cooling-target-and-selection"]["selector_compatibility"]
        self.assertEqual(compatibility["compared_stocks"], ["260a", "38a8", "260b", "38aa", "4911"])
        self.assertEqual(compatibility["differing_object"]["end_exclusive"], "0x8018AFC0")
        self.assertEqual(compatibility["differing_object"]["changed_bytes"], 10)
        self.assertEqual(compatibility["raw4_request"]["signed_input_threshold"], 320)
        self.assertEqual(compatibility["raw4_request"]["adjacent_scaled_inputs"], [315, 322])
        self.assertEqual(compatibility["bounded_publication"]["blended_base_csl"], [10200, 9700])
        self.assertEqual(compatibility["bounded_publication"]["committed_base_csl"], [9500, 8500])
        self.assertEqual(
            [row["outputs"] for row in report["supplied_input_witnesses"]],
            [[5500, 6500], [5500, 6500], [19500, 18000], [1000, 2000], [13429, 14100],
             [120, 16], [2535, 7605], [1150, 1075]],
        )
