#!/usr/bin/env python3
"""Render selected three-way SWFL comparisons without modifying firmware."""

import argparse
import hashlib
import html
import struct
from pathlib import Path

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.swfl.compare_s55_swfl import BASE, load_package
from scripts.charts.render_comparison_charts import FIGURES, TABLES, render_panel, text


ORIGIN = 0x180000
SERIES = ("Manual", "DKG", "CSL")
PACKAGES = {
    "Manual": ("260a", "73bf0287b34265a63017c5c56812a54dc56e35c7bfbd6ca35b9936265d185e96"),
    "DKG": ("260b", "da9bff31e85f54ff310f50c9c87c717e434f7615060d6ab019bedfa5381ea64c"),
    "CSL": ("4911", "90a00986d2aacab30499e23eda8ef626fb2cefb0e4cb9d0951c4cfc9e2485aa7"),
}
SHIFT_OFFSET = 0x1A8810

STYLE = """<style>
.bg{fill:#0b1220}.card{fill:#141f32;stroke:#2c3b52}
.title{font:700 29px sans-serif;fill:#f1f5f9}.header-sub{font:16px sans-serif;fill:#a8b8ce}
.panel-title{font:700 19px sans-serif;fill:#eef4fc}.subtitle{font:13px sans-serif;fill:#a8b8ce}
.axis-label{font:13px sans-serif;fill:#d7e3f2}.tick{font:12px sans-serif;fill:#a8b8ce}
.grid{stroke:#33445c;stroke-width:1}.axis{fill:none;stroke:#8da1b9}
.line{fill:none;stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
.line.manual{stroke:#79bdf5;stroke-dasharray:8 5}.line.dkg{stroke:#82d8c3;stroke-dasharray:2 5}
.line.csl{stroke:#ffb15e}.point.manual{fill:#141f32;stroke:#79bdf5;stroke-width:1.5}
.point.dkg{fill:#82d8c3;stroke:#141f32;stroke-width:1}.point.csl{fill:#ffb15e;stroke:#141f32;stroke-width:1}
.legend{font:15px sans-serif;fill:#e2edf9}.foot{font:13px sans-serif;fill:#b5c4d7}
.zero{fill:#273b53;stroke:#0b1220}.one{fill:#ffb15e;stroke:#0b1220}
</style>"""


def load_inputs(directory):
    images = {}
    spans = [(SHIFT_OFFSET, 210)]
    for table in TABLES.values():
        rows, cols = table.dimensions
        spans.append((table.offset, 2 + 2 * (rows + cols) + rows * cols * struct.calcsize(table.cell_format)))
    for name, (identifier, expected) in PACKAGES.items():
        binary, mapping = load_package(directory, identifier)
        if hashlib.sha256(binary).hexdigest() != expected:
            raise ValueError(f"{identifier}: package hash does not match the documented input")
        for offset, length in spans:
            start = offset - ORIGIN
            data = binary[start:start + length]
            if len(data) != length or any(mapping.get(BASE + offset + i) != value for i, value in enumerate(data)):
                raise ValueError(f"{identifier}: missing or mismapped chart span at {offset:#x}")
        images[name] = binary
    return images


def line_chart(title, subtitle, panels, footer, images):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="975" viewBox="0 0 1200 975" role="img">',
        f"<title>{html.escape(title)} — manual, DKG and CSL stored table slices</title>",
        f"<desc>{html.escape(subtitle)}. Lines connect stored knots and may overlap. {html.escape(footer)}</desc>",
        STYLE, '<rect width="1200" height="975" rx="18" class="bg"/>',
        text(32, 49, title, "title"), text(32, 76, subtitle, "header-sub"),
    ]
    for x, name, label in ((34, "manual", "Base manual 260a"),
                           (280, "dkg", "Base DKG 260b"),
                           (510, "csl", "CSL DKG 4911")):
        out.append(f'<line x1="{x}" y1="105" x2="{x + 38}" y2="105" class="line {name}"/>')
        out.append(text(x + 48, 110, label, "legend"))
    out.append(text(800, 110, "Overlapping lines can hide a series", "foot"))
    for i, panel in enumerate(panels):
        out.append(render_panel(panel, images, 32 + (i % 2) * 581, 135 + (i // 2) * 395,
                                origin=ORIGIN, series_names=SERIES))
    out.append(text(32, 932, footer, "foot"))
    out.append(text(32, 953, "Stored knots joined by straight lines; XDF labels and units are hypotheses.", "foot"))
    return "\n".join(out) + "\n</svg>\n"


def shift_chart(images):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="900" viewBox="0 0 1200 900" role="img">',
        '<title>Shift-related table: manual, DKG and CSL stored cells</title>',
        '<desc>Three 10 by 18 raw cell grids. Zero is dark and one is orange. Axis meanings are unverified.</desc>',
        STYLE, '<rect width="1200" height="900" rx="18" class="bg"/>',
        text(32, 48, "SHIFT-RELATED TABLE CANDIDATE", "title"),
        text(32, 74, "Header 0x1A8810 | raw stored cells | XDF label is not independently verified", "header-sub"),
    ]
    start = SHIFT_OFFSET - ORIGIN
    for idx, (name, label) in enumerate((("Manual", "Base manual 260a"),
                                         ("DKG", "Base DKG 260b"),
                                         ("CSL", "CSL DKG 4911"))):
        data = images[name][start:start + 210]
        if len(data) != 210 or data[:2] != bytes((10, 18)) or any(v not in (0, 1) for v in data[30:]):
            raise ValueError(f"{name}: unexpected shift table format or cell values")
        y = 105 + idx * 240
        out.append(f'<g data-series="{name}"><rect x="32" y="{y}" width="1136" height="224" rx="14" class="card"/>')
        out.append(text(54, y + 29, label, "panel-title"))
        out.append(text(680, y + 58, f"Raw 1 cells: {data[30:].count(1)} / 180", "legend"))
        out.append(text(680, y + 84, "Dark = 0   |   Orange = 1", "foot"))
        out.append(text(680, y + 110, "Axis labels are raw values,", "foot"))
        out.append(text(680, y + 130, "not confirmed gears or modes.", "foot"))
        for column, value in enumerate(data[12:30]):
            out.append(text(117 + column * 29, y + 57, str(value), "tick", "middle"))
        for row, value in enumerate(data[2:12]):
            out.append(text(94, y + 74 + row * 14, str(value if value < 128 else value - 256), "tick", "end"))
            for col in range(18):
                cell = data[30 + row * 18 + col]
                out.append(f'<rect x="{103 + col * 29}" y="{y + 61 + row * 14}" width="28" height="13" '
                           f'class="{"one" if cell else "zero"}" data-row="{row}" data-col="{col}" data-cell="{cell}"/>')
        out.append("</g>")
    out.append(text(32, 857, "Cells are stored configuration values, not observed rev-matching behavior.", "foot"))
    out.append(text(32, 878, "Repeated first-axis knot 8 is retained as stored; live input meanings remain unknown.", "foot"))
    return "\n".join(out) + "\n</svg>\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, default=Path("bmw/swe/swfl"))
    parser.add_argument("--output-dir", type=Path, default=Path("research/figures"))
    args = parser.parse_args()
    images = load_inputs(args.packages)
    for key, filename in (("S55_comparison_turbo.svg", "S55_manual_dkg_csl_turbo.svg"),
                          ("S55_comparison_ignition.svg", "S55_manual_dkg_csl_ignition.svg")):
        title, subtitle, panels, footer = FIGURES[key]
        (args.output_dir / filename).write_text(line_chart(title, subtitle, panels, footer, images), encoding="utf-8")
        print(f"Wrote {args.output_dir / filename}")
    path = args.output_dir / "S55_manual_dkg_csl_shift.svg"
    path.write_text(shift_chart(images), encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
