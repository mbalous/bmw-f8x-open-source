import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.transfer.audit_s55_manual_csl import IDS, package_record
from scripts.swfl.compare_s55_swfl import VERSION
from scripts.swfl.validate_s55_tail_fields import (
    CRC_RESIDUE, FINAL, FIRST, calculate_fields, crc_suffix, validate_main, validate_subrange,
    validation_rows,
)


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "bmw-ecu-archive/psdzdata/swe/swfl"


def stock_main(identifier):
    binary, layout, _ = package_record(DIRECTORY, identifier, VERSION, ("main", "descriptor"))
    start, end, _, _ = layout[0]
    return binary[start:end]


class TailFieldValidationTests(unittest.TestCase):
    def test_crc_inverse_against_forward_crc_for_distinct_prefixes(self):
        for prefix in (b"", b"\0", b"123456789", bytes(range(256))):
            with self.subTest(prefix=prefix[:10]):
                suffix = crc_suffix(zlib.crc32(prefix))
                self.assertEqual(zlib.crc32(prefix + suffix), CRC_RESIDUE)

    def test_calculation_does_not_read_either_stored_field(self):
        original = stock_main("260a")
        expected = calculate_fields(original)
        changed = bytearray(original)
        for offset in (FIRST, FINAL):
            changed[offset:offset + 4] = bytes(byte ^ 0xFF for byte in changed[offset:offset + 4])
        self.assertEqual(calculate_fields(changed), expected)
        result = validate_main(changed)
        self.assertFalse(result["first_match"])
        self.assertFalse(result["final_match"])
        self.assertFalse(result["extended_crc_match"])
        self.assertEqual(bytes(changed[FIRST:FIRST + 4]),
                         bytes(byte ^ 0xFF for byte in original[FIRST:FIRST + 4]))

    def test_each_field_corruption_and_covered_data_are_detected(self):
        original = stock_main("4911")
        expected_first, _ = calculate_fields(original)
        for offset, first_match, final_match in (
                (FIRST, False, True), (FINAL, True, False), (FIRST + 4, True, False)):
            changed = bytearray(original)
            changed[offset] ^= 1
            result = validate_main(changed)
            self.assertEqual((result["first_match"], result["final_match"]),
                             (first_match, final_match))
        changed = bytearray(original)
        changed[0x1000] ^= 1
        self.assertNotEqual(calculate_fields(changed)[0], expected_first)
        self.assertFalse(validate_main(changed)["first_match"])
        for invalid in (b"", original[:-1], original + b"\0"):
            with self.assertRaises(ValueError):
                calculate_fields(invalid)

    def test_all_fifteen_stock_pairs_and_saved_report(self):
        rows = list(validation_rows(DIRECTORY))
        self.assertEqual(len(rows), 15)
        for row in rows:
            with self.subTest(identifier=row["identifier"]):
                self.assertTrue(row["first_match"])
                self.assertTrue(row["final_match"])
                self.assertTrue(row["extended_crc_match"])
                self.assertTrue(row["subrange_match"])
                self.assertEqual((row["subrange_start"], row["subrange_end_exclusive"],
                                  row["subrange_field"]),
                                 ("0x801B9880", "0x801BB6A8", "0x801BB6A4"))
                self.assertEqual(row["crc_through_first"], "0xBC504CA5")
                self.assertEqual(row["crc_before_final"], "0x00E929A9")
                self.assertEqual(row["sum_plus_final"], "0xD01FE500")
        report = ROOT / "research/differences/s55-manual-csl-evidence/audit/tail-field-validation.csv"
        with report.open(newline="") as stream:
            saved = list(csv.DictReader(stream))
        self.assertEqual(saved, [{key: str(value) for key, value in row.items()} for row in rows])

    def test_subrange_checks_prefix_and_field_but_not_next_object(self):
        binary, layout, _ = package_record(DIRECTORY, "260a", VERSION, ("main", "descriptor"))
        start, _, target, _ = layout[0]
        for address, expected_match in ((0x801B9880, False), (0x801BB6A6, False),
                                        (0x801BB6A8, True), (target + FIRST, True),
                                        (target + FINAL, True)):
            with self.subTest(address=hex(address)):
                changed = bytearray(binary)
                changed[start + address - target] ^= 1
                self.assertEqual(validate_subrange(changed, layout)["subrange_match"], expected_match)

    def test_cli_fails_explicitly_without_repairing_corrupt_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for identifier in IDS:
                for kind in ("bin", "xml"):
                    name = f"swfl_0000{identifier}.{kind}.{VERSION}"
                    shutil.copyfile(DIRECTORY / name, directory / name)
            path = directory / f"swfl_000038b0.bin.{VERSION}"
            binary, layout, _ = package_record(directory, "38b0", VERSION, ("main", "descriptor"))
            corrupt = bytearray(binary)
            corrupt[layout[0][0] + FIRST] ^= 1
            path.write_bytes(corrupt)
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/swfl/validate_s55_tail_fields.py"),
                 "--swfl", str(directory)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Tail-field validation failed: 000038b0", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(path.read_bytes(), corrupt)
