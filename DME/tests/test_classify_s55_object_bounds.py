import csv
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scripts.transfer.classify_s55_object_bounds as bounds


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


class ObjectBoundsTests(unittest.TestCase):
    def test_retained_evidence_replays_and_partitions_the_exact_workset(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            subprocess.run([sys.executable, str(bounds.ROOT / "scripts/transfer/classify_s55_object_bounds.py"),
                            "--output-dir", directory], check=True, capture_output=True)
            for name in ("mixed-object-boundaries.csv", "uncatalogued-direct-reads.csv",
                         "uncatalogued-object-classification.csv", "gate-a-reader-trace.csv"):
                self.assertEqual((output / name).read_bytes(), (bounds.EVIDENCE / name).read_bytes())
            mixed = read_csv(output / "mixed-object-boundaries.csv")
            actual = [(r["start"], r["end_exclusive"], int(r["direct_changed_bytes"]),
                       int(r["changed_at_common_raw_knots"]), int(r["common_raw_knots"]))
                      for r in mixed]
            self.assertEqual(actual, [
                ("0x801A5BD2", "0x801A5C62", 99, 60, 60),
                ("0x801A5CF2", "0x801A5D82", 15, 15, 60),
                ("0x801A6538", "0x801A65C8", 33, 28, 60),
                ("0x801A6658", "0x801A66E8", 38, 27, 60),
                ("0x801AC364", "0x801AC482", 45, 33, 120),
                ("0x801BA01E", "0x801BA11E", 98, 98, 256),
            ])
            self.assertEqual(mixed[-1]["matched_raw_input_witness"], "(31, 0): 1 -> 2")
            frozen = read_csv(bounds.EVIDENCE / "calibration-five-way-map.csv")
            expected = [(addr, r["mapping_action"]) for r in frozen
                        if r["outside_registered_storage"] == "True"
                        and r["mapping_action"] in (bounds.CSL, bounds.COMP)
                        for addr in range(int(r["target_start"], 16), int(r["target_end_exclusive"], 16))]
            rows = read_csv(output / "uncatalogued-object-classification.csv")
            actual = [(addr, r["baseline_class"]) for r in rows
                      for addr in range(int(r["start"], 16), int(r["end_exclusive"], 16))]
            self.assertEqual(actual, expected)
            counts = Counter()
            for row in rows:
                self.assertEqual(row["decision"], "retain-260a; not an approved transfer")
                counts[row["classification"]] += int(row["bytes"])
            self.assertEqual(counts, {"code-bounded": 2904, "direct-read-only": 248,
                                      "integrity": 1})
            trace = read_csv(output / "gate-a-reader-trace.csv")
            addresses = [addr for row in trace
                         for addr in range(int(row["start"], 16), int(row["end_exclusive"], 16))]
            self.assertEqual(len(set(addresses)), len(addresses))
            self.assertEqual(len(addresses), 492)
            self.assertTrue(set(range(0x801BB6A4, 0x801BB6A7)).isdisjoint(addresses))
            outcomes = {r["start"]: r for r in trace}
            self.assertEqual(outcomes["0x801BB6A7"]["classification"], "integrity")
            self.assertEqual((outcomes["0x801B9D39"]["object_start"],
                              outcomes["0x801B9D39"]["object_end_exclusive"]),
                             ("0x801B9D1E", "0x801B9D5E"))
            self.assertIn("801440AA load", outcomes["0x801CEFA0"]["trace_outcome"])
            self.assertIn("800CDCBC", outcomes["0x801DBB5C"]["trace_outcome"])
            for candidate, start, end in (
                ("0x8018FB0C", "0x8018FAFC", "0x8018FB16"),
                ("0x8019AAA4", "0x8019AA9A", "0x8019AAFC"),
                ("0x801D91B2", "0x801D91B1", "0x801D91BB"),
                ("0x80184CA0", "0x80184BAA", "0x80184CF4"),
                ("0x801BD4B0", "0x801BD43A", "0x801BDD56"),
                ("0x801BF480", "0x801BEB36", "0x801C4444"),
                ("0x801D7A2C", "0x801D79E0", "0x801D7A3C"),
                ("0x801D9138", "0x801D912C", "0x801D9158"),
                ("0x801D9164", "0x801D9158", "0x801D9184"),
                ("0x801DAA28", "0x801DAA22", "0x801DAA32"),
                ("0x801DAA76", "0x801DAA74", "0x801DAA9A"),
            ):
                row = outcomes[candidate]
                self.assertEqual((row["classification"], row["object_start"],
                                  row["object_end_exclusive"]), ("code-bounded", start, end))
            for candidate, start, end in (
                ("0x801CD524", "0x801CD524", "0x801CD525"),
                ("0x801CD564", "0x801CD564", "0x801CD566"),
                ("0x801CD884", "0x801CD884", "0x801CD885"),
                ("0x801D95EA", "0x801D95EA", "0x801D95EC"),
                ("0x801D95EE", "0x801D95EE", "0x801D95F0"),
            ):
                row = outcomes[candidate]
                self.assertEqual((row["classification"], row["object_start"],
                                  row["object_end_exclusive"]), ("direct-read-only", start, end))

    def test_read_requires_width_and_nonoverlapping_program_evidence(self):
        start = 0x80180010
        candidates = [{"classification": "unresolved", "start": bounds.hx(addr),
                       "end_exclusive": bounds.hx(addr + 1)}
                      for addr in (start, start + 4, start + 8, start + 12, start + 16)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "refs.csv"
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("target", "source", "instruction", "reference_type", "image_sha256"))
                for target, source, instruction, kind in (
                    (start, 0x80069992, "ld.w d0,[a4]", "READ"),
                    (start + 2, 0x8006999E, "ld.hu d0,[a4]", "READ"),
                    (start + 4, 0x80069992, "ld.a a0,[a4]", "READ"),
                    (start + 8, 0x80069992, "ld.bu d0,[a4]", "STRAIGHT_LINE_CONSTANT"),
                    (start + 12, 0x80190000, "ld.bu d0,[a4]", "READ"),
                    (start + 16, 0x80069992, "ld.hu d0,[a4]", "READ"),
                ):
                    writer.writerow((bounds.hx(target), bounds.hx(source), instruction, kind,
                                     bounds.CSL_IMAGE_HASH))
            fields, evidence = bounds.fixed_read_spans(path, candidates)
        self.assertEqual([(f.start, f.end) for f in fields], [(start + 16, start + 18)])
        self.assertEqual(len(evidence), 1)
