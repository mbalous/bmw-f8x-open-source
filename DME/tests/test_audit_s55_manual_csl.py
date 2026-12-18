import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scripts.transfer.audit_s55_manual_csl as audit
import scripts.transfer.review_s55_transfer as review


class ManualCslAuditTests(unittest.TestCase):
    def test_static_review_is_complete_conservative_and_reproducible(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            summary = review.write_review(root / "bmw-ecu-archive/psdzdata/swe/swfl", root / "bmw-ecu-archive/dme_bin", review.XDF, output)
            self.assertEqual(summary["payload_bytes"], 523264)
            self.assertEqual(summary["manual_vs_csl_different"], 13013)
            self.assertEqual(summary["outside_registered_storage_bytes"], 7322)
            self.assertEqual(summary["outside_registered_storage_by_pattern"], {
                "csl-matches-base-dkg": 4164, "csl-only": 3153, "all-different": 5,
            })
            mapping = summary["five_way_mapping"]
            self.assertEqual(sum(mapping["payload_bytes_by_action"].values()), 523264)
            self.assertEqual(mapping["manual_vs_csl_differences_by_action"], {
                "preserve-260a-transmission": 4857, "competition-shared-candidate": 2884,
                "CSL-specific-candidate": 5254, "exclude-known-metadata": 18,
            })
            self.assertEqual(mapping["outside_registered_storage_differences_by_action"], {
                "preserve-260a-transmission": 4169, "competition-shared-candidate": 104,
                "CSL-specific-candidate": 3049,
            })
            self.assertEqual(mapping["mixed_registered_storage_spans"], 6)
            ramp, record = mapping["manual_donor_decisions"]
            self.assertEqual((ramp["start"], ramp["end_exclusive"], ramp["source"]),
                             ("0x801AAF08", "0x801AAF3A", "260a"))
            self.assertEqual(ramp["selected_disputed_hex"], "ffffffff94")
            self.assertEqual(ramp["upper_endpoint_raw"],
                             {"260a": 660, "38a8": 6554, "260b": 524, "38aa": 6554, "4911": 524})
            self.assertEqual(record["source"], "260a")
            self.assertEqual(record["selected_disputed_hex"], "1e3a")
            self.assertEqual(record["stock_object_hex"]["260a"], "00010d001e3affc9")
            self.assertEqual(summary["proposed_transfers"], [])
            self.assertFalse(summary["static_transfer_ready"])
            with (output / "static-transfer-ranges.csv").open(newline="") as stream:
                ranges = list(csv.DictReader(stream))
            self.assertEqual(sum(int(row["byte_count"]) for row in ranges), 523264)
            self.assertEqual({row["disposition"] for row in ranges},
                             {"equal-no-transfer", "preserve-260a", "integrity-no-transfer"})
            for name in ("static-transfer-ranges.csv", "static-transfer-storage.csv",
                         "static-transfer-descriptors.csv", "static-transfer-review.json",
                         "static-identity-labels.csv", "static-residual-storage.csv",
                         "calibration-five-way-map.csv", "calibration-five-way-storage.csv"):
                self.assertEqual((output / name).read_bytes(), (review.EVIDENCE / name).read_bytes())
            with (output / "static-identity-labels.csv").open(newline="") as stream:
                identities = {row["package"]: row for row in csv.DictReader(stream)}
            self.assertEqual(identities["38aa"]["byte_801d2ca1"], "0x34")
            self.assertEqual(identities["38a8"]["byte_801d2ca1"], "0x00")
            self.assertEqual(identities["38aa"]["label"][23], "4")
            with (output / "static-residual-storage.csv").open(newline="") as stream:
                residuals = {(row["package"], row["target_start"]): row
                             for row in csv.DictReader(stream)}
            self.assertEqual(len(residuals), 60)
            self.assertEqual(residuals["260a", "0x801A73C8"]["axis1_raw"],
                             "200;1000;1600;2400;3200;4400")
            self.assertEqual(residuals["4911", "0x801A73C8"]["cells_raw"],
                             "220;110;100;100;700;2300")
            self.assertEqual(residuals["260a", "0x801ACA8C"]["axis1_raw"].split(";")[0], "40")
            self.assertEqual(residuals["4911", "0x801ACA8C"]["axis1_raw"].split(";")[0], "0")

    def test_five_way_calibration_groups_and_competition_narrowing(self):
        cases = (
            ((1, 1, 2, 2, 3), "repeated-gearbox-values", "distinct-from-both-DKG",
             "preserve-260a-transmission"),
            ((1, 3, 2, 4, 5), "both-pairs-variant-dependent", "distinct-from-both-DKG",
             "preserve-260a-transmission"),
            ((1, 2, 2, 2, 3), "base-only-gearbox-contrast", "distinct-from-both-DKG",
             "preserve-260a-transmission"),
            ((1, 2, 1, 3, 4), "competition-only-gearbox-contrast", "distinct-from-both-DKG",
             "preserve-260a-transmission"),
            ((1, 2, 1, 2, 2), "no-gearbox-contrast", "competition-shared",
             "competition-shared-candidate"),
            ((1, 1, 1, 1, 2), "no-gearbox-contrast", "distinct-from-both-DKG",
             "CSL-specific-candidate"),
            ((1, 2, 1, 2, 1), "no-gearbox-contrast", "base-shared",
             "already-matches-CSL"),
        )
        payloads = {identifier: bytes(values[index] for values, *_ in cases)
                    for index, identifier in enumerate(review.FACTORIAL_IDS)}
        span = dict(target_start=hex(audit.START),
                    target_end_exclusive=hex(audit.START + len(cases)), xdf_storage_candidates="")
        rows = list(review.factorial_rows(payloads, [span], end=audit.START + len(cases)))
        self.assertEqual(sum(row["byte_count"] for row in rows), len(cases))
        for row, (values, gearbox, relation, action) in zip(rows, cases, strict=True):
            self.assertEqual(row["byte_count"], 1)
            self.assertEqual((row["transmission_evidence"], row["csl_dkg_relation"],
                              row["mapping_action"]), (gearbox, relation, action))
            self.assertEqual(row["manual_vs_csl_different"], values[0] != values[4])
            self.assertEqual([row[f"start_byte_{identifier}"] for identifier in review.FACTORIAL_IDS],
                             [f"0x{value:02X}" for value in values])
        obj = dict(object="sample", title="mixed span", target_start=span["target_start"],
                   target_end_exclusive=span["target_end_exclusive"])
        mixed = list(review.factorial_object_rows([obj], rows))[0]
        self.assertEqual(mixed["transmission_preservation_bytes"], 4)
        self.assertEqual(mixed["competition_shared_candidate_bytes"], 1)
        self.assertEqual(mixed["csl_specific_candidate_bytes"], 1)
        self.assertTrue(mixed["mixed_transmission_and_candidate"])
        for bad in (dict(payloads, **{"38aa": b""}),
                    {key: value for key, value in payloads.items() if key != "38a8"}):
            with self.assertRaisesRegex(ValueError, "controls"):
                list(review.factorial_rows(bad, [span], end=audit.START + len(cases)))

    def test_five_way_excludes_known_metadata_and_rejects_bad_coverage(self):
        start = 0x801FFB78
        payloads = {identifier: bytes([index]) * 4
                    for index, identifier in enumerate(review.FACTORIAL_IDS)}
        span = dict(target_start=hex(start), target_end_exclusive=hex(start + 4),
                    xdf_storage_candidates="integrity:801ffb78")
        rows = list(review.factorial_rows(payloads, [span], start, start + 4))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mapping_action"], "exclude-known-metadata")
        self.assertEqual(rows[0]["scope"], "integrity")
        for spans in ([dict(span, target_start=hex(start + 1))], [span, span], []):
            with self.assertRaises(ValueError):
                list(review.factorial_rows(payloads, spans, start, start + 4))
        start = 0x801D2CA1
        span.update(target_start=hex(start), target_end_exclusive=hex(start + 4),
                    xdf_storage_candidates="")
        rows = list(review.factorial_rows(payloads, [span], start, start + 4))
        self.assertEqual(rows[0]["scope"], "identity")
        self.assertEqual(rows[0]["mapping_action"], "exclude-known-metadata")

    def test_range_review_rejects_gaps_and_preserves_unknown_differences(self):
        def row(start, end):
            return dict(target_start=hex(start), target_end_exclusive=hex(end),
                        pattern="csl-only", xdf_storage_candidates="")
        rows = list(review.review_ranges([row(audit.START, audit.END)]))
        self.assertEqual(rows[0]["disposition"], "preserve-260a")
        self.assertEqual(rows[0]["semantic_status"], "unresolved")
        self.assertEqual(rows[0]["decision_status"], "CSL-transfer-blocked")
        for pattern in ("csl-matches-base-dkg", "all-different"):
            preserved = list(review.review_ranges([
                dict(row(audit.START, audit.END), pattern=pattern)
            ]))[0]
            self.assertEqual(preserved["decision_status"], "manual-preservation-required")
            self.assertEqual(preserved["disposition"], "preserve-260a")
            self.assertEqual(preserved["semantic_status"], "unresolved")
        for invalid in ([row(audit.START + 1, audit.END)],
                        [row(audit.START, audit.END - 1)],
                        [row(audit.START, audit.END), row(audit.START, audit.END)]):
            with self.assertRaises(ValueError):
                list(review.review_ranges(invalid))
        with tempfile.TemporaryDirectory() as temporary:
            xdf = Path(temporary) / "changed.xdf"
            xdf.write_bytes(b"<XDFFORMAT/>")
            with self.assertRaisesRegex(ValueError, "XDF hash changed"):
                review.create_review(Path(temporary), Path(temporary), xdf)

    def test_static_spec_rejects_partial_and_unsupported_objects(self):
        objects = review.traced_objects()
        key = "trace:801a5bd2"
        obj = objects[key]
        proposal = dict(object=key, start=obj["start"], end_exclusive=obj["end_exclusive"],
                        source="4911", baseline="260a")
        with self.assertRaisesRegex(ValueError, "unresolved"):
            review.validate_proposals([proposal], objects)
        with self.assertRaisesRegex(ValueError, "partial"):
            review.validate_proposals([dict(proposal, start=obj["start"] + 1)], objects)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            review.validate_proposals([dict(proposal, object="descriptor")], objects)

    def test_readiness_command_fails_and_only_exports_evidence(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            command = [sys.executable, str(root / "scripts/transfer/review_s55_transfer.py"),
                       "--output-dir", temporary, "--require-ready"]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("NO-GO", result.stdout)
            self.assertIn("blocked", result.stderr)
            self.assertEqual({path.suffix for path in Path(temporary).iterdir()}, {".csv", ".json"})
            summary = json.loads((Path(temporary) / "static-transfer-review.json").read_text())
            self.assertEqual(summary["proposed_changed_bytes"], 0)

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
