import importlib.util
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/swfl/compare_s55_swfl.py"
SPEC = importlib.util.spec_from_file_location("compare_s55_swfl", SCRIPT)
compare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compare)


class CompareSwflTests(unittest.TestCase):
    def test_inventory_compares_patterns_across_segment_gaps(self):
        samples = {
            "260a": b"\x01\x05\x03\x08",
            "260b": b"\x01\x06\x04\x09",
            "4911": b"\x02\x06\x03\x0a",
            "38a8": b"\x01\x05\x03\x08",
            "38aa": b"\x01\x06\x03\x08",
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            for identifier, binary in samples.items():
                stem = f"swfl_0000{identifier}"
                (path / f"{stem}.bin.029_040_254").write_bytes(binary)
                (path / f"{stem}.xml.029_040_254").write_text(f"""<BINARY-HEADER>
                  <SD SI="Identifier">0000{identifier}</SD><SD SI="Version">029_040_254</SD>
                  <FLASH-SEGMENT COMPRESSION-STATUS="UNCOMPRESSED">
                    <SOURCE-START-ADDRESS>0</SOURCE-START-ADDRESS>
                    <SOURCE-END-ADDRESS>1</SOURCE-END-ADDRESS>
                    <TARGET-START-ADDRESS>80180000</TARGET-START-ADDRESS>
                    <TARGET-END-ADDRESS>80180001</TARGET-END-ADDRESS>
                  </FLASH-SEGMENT>
                  <FLASH-SEGMENT COMPRESSION-STATUS="UNCOMPRESSED">
                    <SOURCE-START-ADDRESS>2</SOURCE-START-ADDRESS>
                    <SOURCE-END-ADDRESS>3</SOURCE-END-ADDRESS>
                    <TARGET-START-ADDRESS>80180100</TARGET-START-ADDRESS>
                    <TARGET-END-ADDRESS>80180101</TARGET-END-ADDRESS>
                  </FLASH-SEGMENT>
                </BINARY-HEADER>""")
            output = path / "inventory.csv"
            subprocess.run([sys.executable, str(SCRIPT), str(path), "--csv", str(output)], check=True, capture_output=True)
            with output.open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(
                [(row["target_start"], row["equality"], row["competition_pair_equal"]) for row in rows],
                [("0x80180000", "BG2_HG_EU6=BG2_DKG_EU6!=CSL_DKG_EU6", "True"),
                 ("0x80180001", "BG2_DKG_EU6=CSL_DKG_EU6!=BG2_HG_EU6", "False"),
                 ("0x80180100", "BG2_HG_EU6=CSL_DKG_EU6!=BG2_DKG_EU6", "True"),
                 ("0x80180101", "all-different", "True")],
            )

    def test_segment_gaps_use_target_addresses(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "swfl_0000260a.bin.029_040_254").write_bytes(b"abcd")
            xml = """<BINARY-HEADER xmlns="binary-header.xsd"><BINARY-FLASHBLOCK>
              <SD SI="Identifier">0000260a</SD><SD SI="Version">029_040_254</SD>
              <FLASH-SEGMENT COMPRESSION-STATUS="UNCOMPRESSED">
                <SOURCE-START-ADDRESS>0</SOURCE-START-ADDRESS>
                <SOURCE-END-ADDRESS>1</SOURCE-END-ADDRESS>
                <TARGET-START-ADDRESS>80180000</TARGET-START-ADDRESS>
                <TARGET-END-ADDRESS>80180001</TARGET-END-ADDRESS>
              </FLASH-SEGMENT>
              <FLASH-SEGMENT COMPRESSION-STATUS="UNCOMPRESSED">
                <SOURCE-START-ADDRESS>2</SOURCE-START-ADDRESS>
                <SOURCE-END-ADDRESS>3</SOURCE-END-ADDRESS>
                <TARGET-START-ADDRESS>80180100</TARGET-START-ADDRESS>
                <TARGET-END-ADDRESS>80180101</TARGET-END-ADDRESS>
              </FLASH-SEGMENT>
            </BINARY-FLASHBLOCK></BINARY-HEADER>"""
            manifest = path / "swfl_0000260a.xml.029_040_254"
            manifest.write_text(xml)
            _, mapping = compare.load_package(path, "260a")
            self.assertEqual(mapping, {0x80180000: 97, 0x80180001: 98, 0x80180100: 99, 0x80180101: 100})
            manifest.write_text(xml.replace('COMPRESSION-STATUS="UNCOMPRESSED"', 'COMPRESSION-STATUS="COMPRESSED"', 1))
            with self.assertRaisesRegex(ValueError, "compressed"):
                compare.load_package(path, "260a")

    def test_legacy_diff_checks_values_not_only_counts(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "diff.txt"
            maps = {"260b": {0x80180000: 1}, "4911": {0x80180000: 2}}
            path.write_text("0x00180000 01 => 02 0x00180000\n")
            self.assertEqual(compare.verify_radiff(path, maps), 1)
            path.write_text("0x00180000 01 => 03 0x00180000\n")
            with self.assertRaisesRegex(ValueError, "1 values"):
                compare.verify_radiff(path, maps)

    def test_xdf_spans_distinguish_axes_and_reject_strides(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "test.xdf"
            path.write_text("""<XDFFORMAT><XDFTABLE><title>candidate</title>
              <XDFAXIS id="x"><EMBEDDEDDATA mmedaddress="0x180010"
                mmedelementsizebits="16" mmedcolcount="3"/></XDFAXIS>
              <XDFAXIS id="z"><EMBEDDEDDATA mmedaddress="0x180020"
                mmedelementsizebits="16" mmedcolcount="2" mmedmajorstridebits="32"/></XDFAXIS>
            </XDFTABLE></XDFFORMAT>""")
            self.assertEqual(compare.xdf_spans(path), [(0x80180010, 0x80180015, "x", "candidate", "")])

    def test_reference_checks_only_mapped_bytes(self):
        program = {0x80000000: 1, 0x80000002: 3}
        self.assertEqual(compare.verify_reference(program, b"\x01\xff\x03"), 2)
        with self.assertRaisesRegex(ValueError, "1 bytes"):
            compare.verify_reference(program, b"\x01\xff\x04")
        with self.assertRaisesRegex(ValueError, "does not cover"):
            compare.verify_reference(program, b"\x01")

    def test_market_comparison_distinguishes_matching_pairs(self):
        vectors = {
            "260a": b"\x01\x05\x03", "260b": b"\x01\x06\x04", "4911": b"\x02\x06\x04",
            "260c": b"\x01\x05\x03", "260d": b"\x01\x06\x04", "4913": b"\x02\x06\x04",
            "38a8": b"\x01\x05\x09", "38aa": b"\x01\x06\x04",
            "38ac": b"\x01\x05\x03", "38ae": b"\x01\x06\x04",
        }
        counts = compare.compare_markets(vectors)
        self.assertEqual(counts["eu_cs_associated"], 1)
        self.assertEqual(counts["eu_cs_same_us_dkg_values"], 1)
        self.assertEqual(counts["eu_manual_associated"], 2)
        self.assertEqual(counts["eu_manual_same_eu_competition_values"], 1)
        self.assertEqual(counts["eu_manual_same_all_four_pairs"], 1)


if __name__ == "__main__":
    unittest.main()
