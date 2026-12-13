import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.swfl.compare_s55_swfl import load_package, verify_reference


class FirmwareDataTests(unittest.TestCase):
    def test_calibration_packages_and_matching_full_images(self):
        packages = ROOT / "bmw-ecu-archive/psdzdata/swe/swfl"
        images = {
            "260b": "510_S55_BG2_EU6_DKG_254.bin",
            "38aa": "510_S55_Comp_EU6_DKG_254.bin",
            "38b0": "510_S55_GTS_EU6_DKG_254.bin",
            "4911": "510_S55_CSL_EU6_DKG_254.bin",
        }
        identifiers = (
            "260a", "260b", "260c", "260d", "38a8", "38aa", "38ac", "38ae",
            "38b0", "38b2", "4911", "4913", "4a33", "4a37", "4a3b",
        )
        for identifier in identifiers:
            with self.subTest(package=identifier):
                _, mapping = load_package(packages, identifier)
                self.assertTrue(mapping)
                if identifier in images:
                    image = (ROOT / "bmw-ecu-archive/dme_bin" / images[identifier]).read_bytes()
                    self.assertEqual(verify_reference(mapping, image), len(mapping))


if __name__ == "__main__":
    unittest.main()
