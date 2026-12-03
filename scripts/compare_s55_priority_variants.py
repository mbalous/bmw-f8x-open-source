#!/usr/bin/env python3
"""Report six EU6 stock variants' priority conflicts without modifying firmware."""

import argparse
import csv
from pathlib import Path
from struct import unpack

from audit_s55_manual_csl import package_record
from compare_s55_swfl import VERSION
from replay_s55_priority_tables import ROLES, TABLES, read_mapped


VARIANTS = {
    "260a": "Base manual", "38a8": "ZCP manual",
    "260b": "Base DKG", "38aa": "ZCP DKG",
    "4911": "CS DKG", "38b0": "GTS DKG",
}


def groups(values):
    labels = {}
    result = []
    for value in values:
        if value not in labels:
            labels[value] = "MDCGHI"[len(labels)]
        result.append(labels[value])
    return result


def compare_variants(directory):
    packages, tables = {}, {}
    for identifier in VARIANTS:
        binary, spans, record = package_record(directory, identifier, VERSION, ("main", "descriptor"))
        packages[identifier] = record
        tables[identifier] = {
            address: read_mapped(binary, spans, address, 144) for address in TABLES[True]
        }
    objects, rows = [], []
    for role, address in zip(ROLES, TABLES[True]):
        data = {identifier: table[address] for identifier, table in tables.items()}
        offsets = [offset for offset in range(144)
                   if len({data[key][offset] for key in ("260a", "260b", "4911")}) == 3]
        objects.append(dict(
            role=role, header=f"0x{address:08X}", conflict_bytes=len(offsets),
            **dict(zip(VARIANTS, groups(data.values())))))
        for offset in offsets:
            if offset < 24 or offset % 2:
                raise ValueError(f"{address + offset:#x}: conflict is not a signed-cell low byte")
            row = dict(target=f"0x{address + offset:08X}", object_header=f"0x{address:08X}",
                       role=role, object_offset=f"0x{offset:02X}")
            labels = groups([obj[offset] for obj in data.values()])
            for (identifier, obj), label in zip(data.items(), labels):
                row[f"{identifier}_byte"] = f"{obj[offset]:02X}"
                row[f"{identifier}_cell"] = unpack("<h", obj[offset:offset + 2])[0]
                row[f"{identifier}_group"] = label
            rows.append(row)
    return packages, objects, rows


def write_reports(directory, output):
    packages, objects, rows = compare_variants(directory)
    lines = [
        "# Six-way EU6 priority comparison", "",
        "Stock calibrations 029.040.254; common program 1a84-029.040.001.",
        "ZCP means Competition; CS is the package's CSL-labelled calibration.", "",
        "## Exact identities", "",
        "| Variant | SWFL | XML variant | Gearbox | Market |",
        "|---|---|---|---|---|",
    ]
    for identifier, label in VARIANTS.items():
        record = packages[identifier]
        lines.append(f"| {label} | {identifier} | {record['variant']} | "
                     f"{record['gearbox']} | {record['market']} |")
    lines += [
        "", "## Complete-object equality and conflict-byte counts", "",
        "M/D/C are per-row equality groups, not numerical values or donor approvals.",
        "Conflicts select addresses where Base manual, Base DKG and CS all differ.", "",
        "| Role | Header | Conflict bytes | " + " | ".join(VARIANTS.values()) + " |",
        "|---|---|---:|" + "---|" * len(VARIANTS),
    ]
    for obj in objects:
        lines.append(f"| {obj['role']} | {obj['header']} | {obj['conflict_bytes']} | "
                     + " | ".join(obj[key] for key in VARIANTS) + " |")
    patterns = sorted({tuple(row[f"{key}_group"] for key in VARIANTS) for row in rows})
    lines += [
        "", f"Total conflict bytes: **{len(rows)}**.",
        "Observed byte-level equality patterns: "
        + "; ".join("`" + ",".join(pattern) + "`" for pattern in patterns) + ".", "",
        "## Example complete signed 16-bit cells", "",
        "One conflicting cell per object; these are not unsigned byte values.", "",
        "| Role | Cell target | " + " | ".join(VARIANTS.values()) + " |",
        "|---|---|" + "---:|" * len(VARIANTS),
    ]
    for obj in objects:
        row = next(row for row in rows if row["object_header"] == obj["header"])
        lines.append(f"| {row['role']} | {row['target']} | "
                     + " | ".join(str(row[f"{key}_cell"]) for key in VARIANTS) + " |")
    lines += [
        "", "## Interpretation boundary", "",
        "Equality alone does not establish physical function, live activation or a required donor.",
        "Transfer decisions remain unresolved. No modified calibration is generated.",
        "All exact byte/cell values are in priority-six-way-bytes.csv.",
        "See ../S55_manual_CS_gap_analysis.md for the code trace and decision rationale.", "",
        "## Input provenance", "",
    ]
    for identifier, record in packages.items():
        lines += [f"- {identifier} binary SHA-256: `{record['binary_sha256']}`;",
                  f"  XML SHA-256: `{record['xml_sha256']}`."]
    output.mkdir(parents=True, exist_ok=True)
    (output / "priority-six-way-comparison.md").write_text("\n".join(lines) + "\n")
    with (output / "priority-six-way-bytes.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=Path("bmw/swe/swfl"))
    parser.add_argument("--output-dir", type=Path,
                        default=Path("research/differences/s55-manual-csl-evidence"))
    args = parser.parse_args()
    write_reports(args.swfl, args.output_dir)


if __name__ == "__main__":
    main()
