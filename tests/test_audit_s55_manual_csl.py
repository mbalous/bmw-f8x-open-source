import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_s55_manual_csl as audit


class ManualCslAuditTests(unittest.TestCase):
    def test_exact_membership_and_dispositions_in_lossless_ranges(self):
        manual, dkg, csl = b"\0\0\1\1\2\0\0", b"\0\0\2\2\2\0\0", b"\0\0\2\1\3\0\0"
        samples = dict.fromkeys(audit.IDS, dkg)
        samples.update({"260a": manual, "260c": manual, "38a8": manual, "38ac": manual, "4911": csl})
        start = audit.START
        objects = {"1:x": {"start": start + 1, "end_exclusive": start + 4},
                   "1:z": {"start": start + 3, "end_exclusive": start + 5}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ledger.csv"
            coverage, holdout, by_span, by_item = audit.write_ledger(path, samples, objects, start, start + 7)
            with path.open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(
                [(int(r["target_start"], 16) - start, int(r["target_end_exclusive"], 16) - start,
                  r["pattern"], r["xdf_storage_candidates"], r["disposition"]) for r in rows],
                [(0, 1, "same", "", "unreviewed-context"), (1, 2, "same", "1:x", "unreviewed-context"),
                 (2, 3, "csl-matches-base-dkg", "1:x", "unresolved"),
                 (3, 4, "csl-matches-base-hg", "1:x 1:z", "unresolved"),
                 (4, 5, "csl-only", "1:z", "unresolved"), (5, 7, "same", "", "unreviewed-context")],
            )
            self.assertEqual(sum(coverage.values()), 7)
            self.assertEqual(holdout, {"same": 5, "correct-transfer": 2})
            self.assertEqual(by_span["1:x"]["correct-transfer"], 2)
            self.assertEqual(by_item["1"], {"same": 2, "correct-transfer": 2})
            with self.assertRaisesRegex(ValueError, "length"):
                audit.write_ledger(path, samples, objects, start, start + 8)

    def test_holdout_reports_wrong_missed_and_abstained_separately(self):
        cases = [
            ((1, 2, 1, 2, 2, 3), "wrong-transfer"),
            ((1, 1, 1, 1, 2, 3), "missed-change"),
            ((1, 2, 0, 2, 2, 1), "abstained-changed"),
            ((1, 2, 1, 2, 3, 3), "abstained-unchanged"),
        ]
        for values, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(audit.holdout_result(*values), expected)

    def test_xdf_dimensions_shared_spans_and_unsupported_items(self):
        data = b"""<XDFFORMAT><XDFHEADER><BASEOFFSET offset="0"/></XDFHEADER>
          <XDFTABLE><title>A</title>
            <XDFAXIS id="x"><indexcount>2</indexcount><EMBEDDEDDATA mmedaddress="0x180000"
                  mmedelementsizebits="16" mmedcolcount="2"/></XDFAXIS>
            <XDFAXIS id="y"><EMBEDDEDDATA mmedaddress="0x180000"
                  mmedelementsizebits="16" mmedcolcount="2" mmedmajorstridebits="32"/></XDFAXIS>
          </XDFTABLE>
          <XDFCONSTANT><title>B</title><EMBEDDEDDATA mmedaddress="0x180000"
                mmedelementsizebits="32"/></XDFCONSTANT>
          <XDFFLAG><mask>0x01</mask><EMBEDDEDDATA mmedaddress="0x180010"
                mmedelementsizebits="32"/></XDFFLAG></XDFFORMAT>"""
        objects, excluded, shared = audit.xdf_objects(data)
        self.assertEqual(set(objects), {"1:x", "2:XDFCONSTANT"})
        self.assertEqual(objects["1:x"]["end_exclusive"], audit.START + 4)
        self.assertEqual([(key, reason) for key, reason, _ in excluded],
                         [("1:y", "unsupported-layout"), ("3:XDFFLAG", "item-kind-not-counted")])
        self.assertEqual(shared, [["1:x", "2:XDFCONSTANT"]])
