#!/usr/bin/env python3
"""Render selected Base/CS calibration slices without external dependencies."""

import argparse
import hashlib
import html
import math
import struct
from dataclasses import dataclass
from pathlib import Path


EXPECTED_HASHES = {
    "Base": "c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2",
    "CS": "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89",
}


@dataclass(frozen=True)
class Table:
    offset: int
    dimensions: tuple
    axis_formats: tuple
    cell_format: str
    scales: tuple


TABLES = {
    "I": Table(0x1AF8A4, (12, 12), ("h", "h"), "H", (1, 1 / 8, 1 / 65536)),
    "P": Table(0x1AF1DC, (12, 6), ("h", "H"), "h", (1 / 8, 1 / 115.2, 1 / 16)),
    "D": Table(0x1AF292, (14, 14), ("h", "h"), "h", (1 / 8, 1 / 8, 1 / 512)),
    "compressor": Table(0x1AFA84, (20, 16), ("H", "H"), "H", (1 / 8192, 1 / 115.2, 1 / 1024)),
    "main": Table(0x1B541C, (20, 20), ("h", "h"), "b", (1, 1 / 100, 0.5)),
    "protection": Table(0x1B3E76, (20, 10), ("h", "h"), "b", (1, 1 / 100, 0.5)),
}


@dataclass(frozen=True)
class Panel:
    table: str
    title: str
    subtitle: str
    varying_axis: int
    fixed_raw: int
    xlabel: str
    ylabel: str
    shade_after: float = None


FIGURES = {
    "S55_comparison_turbo.svg": (
        "TURBO CONTROL",
        "Selected lookup-table slices | XDF candidate interpretations",
        [
            Panel("I", "I factor", "KF_FATLR_I  ·  3,000 rpm  ·  0x1AF8A4", 1, 3000,
                  "Pressure difference (hPa)", "Table factor (unitless)"),
            Panel("I", "I factor", "KF_FATLR_I  ·  5,000 rpm  ·  0x1AF8A4", 1, 5000,
                  "Pressure difference (hPa)", "Table factor (unitless)"),
            Panel("P", "P candidate", "KF_PDIFF_ATLR_P  ·  flow 194.44 g/s  ·  0x1AF1DC", 0, 22400,
                  "Pressure difference (hPa)", "Table value (hPa)"),
            Panel("D", "D candidate", "KF_PATLR_D  ·  first input 400 hPa  ·  0x1AF292", 1, 3200,
                  "Second input (hPa)", "Table value (hPa)"),
        ],
        "Conditional lookup candidates; these are not final wastegate commands.",
    ),
    "S55_comparison_compressor.svg": (
        "COMPRESSOR CHARACTERISTIC",
        "KF_ATL_PVERD  ·  file header 0x1AFA84  ·  XDF candidate scales",
        [
            Panel("compressor", f"First input {raw / 8192:.4f}",
                  f"Fixed first-axis raw value {raw}", 1, raw,
                  "Flow (g/s)", "Table value (kW)", 51008 / 115.2)
            for raw in (13107, 16548, 19988, 26214)
        ],
        "Shaded: beyond Base's last flow knot; CS adds one knot. Not measured power.",
    ),
    "S55_comparison_ignition.svg": (
        "IGNITION CANDIDATES",
        "Selected RPM slices | XDF candidate interpretations",
        [
            Panel("main", f"Main timing  ·  {load}%",
                  "KF_ZW_PF1  ·  file header 0x1B541C", 0, load * 100,
                  "Engine speed (rpm)", "Table value (degrees)")
            for load in (60, 120, 170)
        ] + [
            Panel("protection", "Protection candidate  ·  170%",
                  "KF_ZW_BEST_BS_PF1  ·  file header 0x1B3E76", 0, 17000,
                  "Engine speed (rpm)", "Table value (degrees)")
        ],
        "Conditional and blended lookup candidates; these are not final spark timing.",
    ),
}


def decode(image, table, origin=0):
    offset = table.offset - origin
    n, m = struct.unpack_from("<BB", image, offset)
    if (n, m) != table.dimensions:
        raise ValueError(f"Unexpected dimensions at {offset:#x}: {n} x {m}")
    pos = offset + 2
    first = struct.unpack_from("<" + table.axis_formats[0] * n, image, pos)
    pos += 2 * n
    second = struct.unpack_from("<" + table.axis_formats[1] * m, image, pos)
    pos += 2 * m
    cells = struct.unpack_from("<" + table.cell_format * (n * m), image, pos)
    if any(a >= b for axis in (first, second) for a, b in zip(axis, axis[1:])):
        raise ValueError(f"Non-increasing axis at {offset:#x}")
    return first, second, cells


def slice_points(image, panel, origin=0):
    table = TABLES[panel.table]
    first, second, cells = decode(image, table, origin)
    fixed_axis = (second, first)[panel.varying_axis]
    fixed_index = fixed_axis.index(panel.fixed_raw)
    varying = (first, second)[panel.varying_axis]
    result = []
    for i, raw in enumerate(varying):
        ix, iy = (i, fixed_index) if panel.varying_axis == 0 else (fixed_index, i)
        cell = cells[ix * len(second) + iy]
        result.append((raw * table.scales[panel.varying_axis], cell * table.scales[2],
                       first[ix], second[iy], cell))
    return result


def ticks(low, high):
    span = high - low
    if span == 0:
        span = max(abs(low) * 0.2, 1)
        low -= span / 2
        high += span / 2
    rough = (high - low) / 4
    base = 10 ** math.floor(math.log10(rough))
    step = next(n * base for n in (1, 2, 2.5, 5, 10) if n * base >= rough)
    start = math.floor(low / step) * step
    end = math.ceil(high / step) * step
    count = round((end - start) / step)
    return [start + i * step for i in range(count + 1)]


def number(value):
    if abs(value) < 1e-10:
        return "0"
    return f"{value:.5g}"


def text(x, y, value, css, anchor="start"):
    return f'<text x="{x}" y="{y}" class="{css}" text-anchor="{anchor}">{html.escape(value)}</text>'


def render_panel(panel, images, x, y, origin=0, series_names=("Base", "CS")):
    series = {name: slice_points(images[name], panel, origin) for name in series_names}
    all_points = [point for points in series.values() for point in points]
    xticks = ticks(min(p[0] for p in all_points), max(p[0] for p in all_points))
    yticks = ticks(min(p[1] for p in all_points), max(p[1] for p in all_points))
    left, top, width, height = x + 72, y + 97, 454, 206
    sx = lambda v: left + (v - xticks[0]) / (xticks[-1] - xticks[0]) * width
    sy = lambda v: top + height - (v - yticks[0]) / (yticks[-1] - yticks[0]) * height
    out = [
        f'<g data-table="{panel.table}" data-varying-axis="{panel.varying_axis}" data-fixed-raw="{panel.fixed_raw}">',
        f'<rect x="{x}" y="{y}" width="555" height="375" rx="14" class="card"/>',
        text(x + 24, y + 31, panel.title, "panel-title"),
        text(x + 24, y + 53, panel.subtitle, "subtitle"),
        text(left, y + 81, panel.ylabel, "axis-label"),
    ]
    if panel.shade_after is not None:
        start = sx(panel.shade_after)
        out.append(f'<rect x="{start:.4f}" y="{top}" width="{left + width - start:.4f}" height="{height}" class="shade"/>')
    for v in yticks:
        yy = sy(v)
        out.append(f'<line x1="{left}" y1="{yy:.4f}" x2="{left + width}" y2="{yy:.4f}" class="grid"/>')
        out.append(text(left - 10, f"{yy + 4:.4f}", number(v), "tick", "end"))
    for v in xticks:
        xx = sx(v)
        out.append(f'<line x1="{xx:.4f}" y1="{top}" x2="{xx:.4f}" y2="{top + height}" class="grid"/>')
        out.append(text(f"{xx:.4f}", top + height + 21, number(v), "tick", "middle"))
    out.append(f'<path d="M {left} {top} V {top + height} H {left + width}" class="axis"/>')
    for name in series_names:
        points = series[name]
        coords = " ".join(f"{sx(p[0]):.4f},{sy(p[1]):.4f}" for p in points)
        out.append(f'<polyline points="{coords}" class="line {name.lower()}"/>')
        for px, py, raw1, raw2, cell in points:
            title = html.escape(f"{name}: x={number(px)}, value={number(py)}; raw axes {raw1}, {raw2}; cell {cell}")
            out.append(
                f'<circle cx="{sx(px):.4f}" cy="{sy(py):.4f}" r="3" '
                f'class="point {name.lower()}" data-series="{name}" data-axis1="{raw1}" '
                f'data-axis2="{raw2}" data-cell="{cell}"><title>{title}</title></circle>'
            )
    out.append(text(left + width / 2, y + 359, panel.xlabel, "axis-label", "middle"))
    out.append("</g>")
    return "\n".join(out)


def render_figure(title, subtitle, panels, footer, images):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="975" viewBox="0 0 1200 975" role="img">',
        f"<title>{html.escape(title)} — Base versus CS calibration slices</title>",
        f"<desc>{html.escape(subtitle)}. Stored table knots are connected by straight lines. {html.escape(footer)}</desc>",
        """<style>
        .bg{fill:#0b1220}.card{fill:#141f32;stroke:#2c3b52;stroke-width:1}
        .title{font:700 29px sans-serif;fill:#f1f5f9;letter-spacing:1px}
        .header-sub{font:16px sans-serif;fill:#a8b8ce}
        .panel-title{font:700 19px sans-serif;fill:#eef4fc}
        .subtitle{font:13px sans-serif;fill:#a8b8ce}
        .axis-label{font:13px sans-serif;fill:#d7e3f2}
        .tick{font:12px sans-serif;fill:#a8b8ce}
        .grid{stroke:#33445c;stroke-width:1}.axis{fill:none;stroke:#8da1b9;stroke-width:1}
        .line{fill:none;stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
        .line.base{stroke:#79bdf5;stroke-dasharray:7 5}.line.cs{stroke:#ffb15e}
        .point.base{fill:#141f32;stroke:#79bdf5;stroke-width:1.5}
        .point.cs{fill:#ffb15e;stroke:#141f32;stroke-width:1}
        .legend{font:15px sans-serif;fill:#e2edf9}.foot{font:13px sans-serif;fill:#b5c4d7}
        .shade{fill:#ffb15e;fill-opacity:.09}
        </style>""",
        '<rect width="1200" height="975" rx="18" class="bg"/>',
        text(32, 49, title, "title"),
        text(32, 76, subtitle, "header-sub"),
        '<line x1="34" y1="105" x2="72" y2="105" class="line base"/>',
        text(82, 110, "Base", "legend"),
        '<line x1="150" y1="105" x2="188" y2="105" class="line cs"/>',
        text(198, 110, "CS", "legend"),
        text(265, 110, "Points = stored knots; lines = ideal linear interpolation", "foot"),
    ]
    for i, panel in enumerate(panels):
        out.append(render_panel(panel, images, 32 + (i % 2) * 581, 135 + (i // 2) * 395))
    out.append(text(32, 932, footer, "foot"))
    out.append(text(32, 953, "Axes and units are XDF interpretations; lines stop at each image's stored endpoints.", "foot"))
    out.append("</svg>\n")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path("bmw/510_S55_BG2_EU6_DKG_254.bin"))
    parser.add_argument("--cs", type=Path, default=Path("bmw/510_S55_CSL_EU6_DKG_254.bin"))
    parser.add_argument("--output-dir", type=Path, default=Path("research/figures"))
    args = parser.parse_args()
    images = {}
    for name, path in (("Base", args.base), ("CS", args.cs)):
        image = path.read_bytes()
        if hashlib.sha256(image).hexdigest() != EXPECTED_HASHES[name]:
            raise ValueError(f"{path} does not match the documented {name} image")
        images[name] = image
    for filename, (title, subtitle, panels, footer) in FIGURES.items():
        svg = render_figure(title, subtitle, panels, footer, images)
        (args.output_dir / filename).write_text(svg, encoding="utf-8")
        print(f"Wrote {args.output_dir / filename}")


if __name__ == "__main__":
    main()
