#!/usr/bin/env python3
"""Report six EU6 stock variants' priority conflicts without modifying firmware."""

import argparse
import csv
from itertools import product
from pathlib import Path
from struct import unpack

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.transfer.audit_s55_manual_csl import package_record
from scripts.swfl.compare_s55_swfl import VERSION
from scripts.priority.replay_s55_priority_tables import (
    ROLES, TABLES, load_tables, lookup, read_mapped, scaled_step, select_state,
    update_control,
)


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


def candidate_rows(directory, conflicts):
    manual = load_tables(directory, "260a")
    csl = load_tables(directory, "4911")
    for conflict in conflicts:
        address = int(conflict["object_header"], 16)
        offset = int(conflict["object_offset"], 16)
        stock, donor = csl[address], manual[address]
        if stock[:24] != donor[:24]:
            raise ValueError(f"{address:#x}: candidate axes differ")
        _, _, *values = unpack("<BB6h10B60h", stock)
        row, column = divmod((offset - 24) // 2, 10)
        low_only = stock[:offset] + donor[offset:offset + 1] + stock[offset + 1:]
        complete = stock[:offset] + donor[offset:offset + 2] + stock[offset + 2:]
        x, y = values[row], values[6 + column]
        yield dict(
            target=conflict["target"], role=conflict["role"],
            object_header=conflict["object_header"], axis1_raw=x, axis2_raw=y,
            manual_bytes=donor[offset:offset + 2].hex().upper(),
            csl_bytes=stock[offset:offset + 2].hex().upper(),
            manual_cell=unpack("<h", donor[offset:offset + 2])[0],
            base_dkg_cell=conflict["260b_cell"],
            csl_cell=unpack("<h", stock[offset:offset + 2])[0],
            low_only_hybrid=unpack("<h", low_only[offset:offset + 2])[0],
            extra_high_byte_changes=int(donor[offset + 1] != stock[offset + 1]),
            stock_lookup_at_knot=lookup(stock, x, y),
            complete_lookup_at_knot=lookup(complete, x, y),
            candidate="260a complete cell, provisional only",
            disposition="unresolved; live activation and physical effect unverified",
        )


def combination_rows(directory):
    csl, manual = (load_tables(directory, key) for key in ("4911", "260a"))
    scenarios = (
        ("state2", 1600, 5, 100, 1000),
        ("state3-boundary", 1600, 5, 330, 1000),
        ("state1", 1600, 5, -200, 1000),
        ("capped", 1600, 5, 100, 120),
        ("interpolated", 1400, 5, 100, 1000),
    )
    for name, x, y, previous, cap in scenarios:
        for choices in product((False, True), repeat=4):
            low, high, cell1, cell2 = (
                lookup((manual if selected else csl)[address], x, y)
                for selected, address in zip(choices, TABLES[True])
            )
            state = select_state(previous, low, high)
            step = scaled_step((cell1, cell2)[state - 1], 64, 16) if state in (1, 2) else None
            published = (update_control((previous, previous), 1, (low, high), step, 0, cap, 0)[3]
                         if step is not None else None)
            yield dict(
                scenario=name, axis1_raw=x, axis2_raw=y, prior=previous, cap=cap,
                **{role: "260a" if selected else "4911"
                   for role, selected in zip(ROLES, choices)},
                lower_value=low, upper_value=high, state=state,
                unit_gain_step=step, simplified_published=published,
                assumptions="enabled;selector set;unit gains;no reset;zero additive and floor",
                confidence="simplified conditional replay; not live ECU behavior",
            )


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
    reports = {
        "priority-six-way-bytes.csv": rows,
        "priority-cell-candidates.csv": list(candidate_rows(directory, rows)),
        "priority-table-combinations.csv": list(combination_rows(directory)),
    }
    for name, report in reports.items():
        with (output / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(report[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=Path("bmw-ecu-archive/psdzdata/swe/swfl"))
    parser.add_argument("--output-dir", type=Path,
                        default=Path("research/differences/s55-manual-csl-evidence/priority"))
    args = parser.parse_args()
    write_reports(args.swfl, args.output_dir)


if __name__ == "__main__":
    main()
