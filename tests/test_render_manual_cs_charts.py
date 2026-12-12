import struct
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scripts.charts.render_manual_cs_charts as charts
from scripts.charts.render_comparison_charts import Panel


class ManualCsChartsTests(unittest.TestCase):
    def test_line_chart_uses_each_package_and_its_own_axes(self):
        panel = Panel("I", "Test", "Raw test", 1, 3000, "input", "value")
        images = {}
        start = 0x1AF8A4 - charts.ORIGIN
        for name, shift, cell in (("Manual", 0, 100), ("DKG", 8, 200), ("CSL", 16, 300)):
            image = bytearray(start + 338)
            struct.pack_into("<BB", image, start, 12, 12)
            struct.pack_into("<12h", image, start + 2, *range(3000, 3012))
            struct.pack_into("<12h", image, start + 26, *(shift + n * 8 for n in range(12)))
            struct.pack_into("<144H", image, start + 50, *([cell] * 144))
            images[name] = bytes(image)
        root = ET.fromstring(charts.line_chart("Test", "Test", [panel], "Test", images))
        circles = root.findall(".//{http://www.w3.org/2000/svg}circle")
        self.assertEqual(len(circles), 36)
        for name, axis, value in (("Manual", "0", "100"), ("DKG", "8", "200"), ("CSL", "16", "300")):
            point = next(c for c in circles if c.get("data-series") == name)
            self.assertEqual((point.get("data-axis2"), point.get("data-cell")), (axis, value))

    def test_shift_chart_preserves_raw_cells_and_rejects_bad_values(self):
        start = charts.SHIFT_OFFSET - charts.ORIGIN
        header = bytes((10, 18, *range(10), *range(18)))
        images = {}
        for name, count in (("Manual", 0), ("DKG", 102), ("CSL", 102)):
            images[name] = bytes(start) + header + bytes([1] * count + [0] * (180 - count))
        root = ET.fromstring(charts.shift_chart(images))
        groups = [g for g in root.findall(".//{http://www.w3.org/2000/svg}g") if g.get("data-series")]
        self.assertEqual([sum(r.get("data-cell") == "1" for r in g) for g in groups], [0, 102, 102])
        images["Manual"] = images["Manual"][:-1] + b"\x02"
        with self.assertRaisesRegex(ValueError, "unexpected shift table"):
            charts.shift_chart(images)


if __name__ == "__main__":
    unittest.main()
