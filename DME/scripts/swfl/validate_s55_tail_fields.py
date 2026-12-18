#!/usr/bin/env python3
"""Validate stock S55 integrity fields without writing calibration bytes."""

import argparse
import csv
import struct
import sys
import zlib
from pathlib import Path

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.transfer.audit_s55_manual_csl import IDS, package_record
from scripts.swfl.compare_s55_swfl import VERSION
from scripts.priority.replay_s55_priority_tables import read_mapped


MAIN_SIZE = 0x7FC00
FIRST = 0x7FB78
FINAL = 0x7FBFC
CRC_RESIDUE = 0xBC504CA5
EXTENDED_CRC_RESIDUE = 0x00E929A9
SUM_RESIDUE = 0xD01FE500
SUBRANGE_DESCRIPTOR = 0x80180058


def crc_suffix(prefix_crc):
    """Solve the 32-bit affine CRC suffix map over GF(2), in stored byte order."""
    baseline = zlib.crc32(bytes(4), prefix_crc)
    basis = [None] * 32
    for bit in range(32):
        vector = zlib.crc32((1 << bit).to_bytes(4, "little"), prefix_crc) ^ baseline
        combination = 1 << bit
        while vector:
            pivot = vector.bit_length() - 1
            if basis[pivot] is None:
                basis[pivot] = vector, combination
                break
            other, mask = basis[pivot]
            vector ^= other
            combination ^= mask
        else:
            raise ValueError("CRC suffix transformation is not invertible")
    remaining = CRC_RESIDUE ^ baseline
    suffix = 0
    while remaining:
        vector, mask = basis[remaining.bit_length() - 1]
        remaining ^= vector
        suffix ^= mask
    return suffix.to_bytes(4, "little")


def sum16(data):
    return sum(value for (value,) in struct.iter_unpack("<H", data))


def calculate_fields(main):
    """Exclude both stored fields; use the independently derived first in the sum."""
    if len(main) != MAIN_SIZE:
        raise ValueError(f"Expected {MAIN_SIZE:#x} mapped main calibration bytes")
    first = crc_suffix(zlib.crc32(main[:FIRST]))
    total = sum16(main[:FIRST]) + sum16(first) + sum16(main[FIRST + 4:FINAL])
    final = ((SUM_RESIDUE - total) & 0xFFFFFFFF).to_bytes(4, "little")
    return first, final


def validate_main(main):
    first, final = calculate_fields(main)
    extended_crc = zlib.crc32(main[:FINAL])
    total = (sum16(main[:FINAL]) + int.from_bytes(main[FINAL:], "little")) & 0xFFFFFFFF
    return {
        "first_stored_bytes": main[FIRST:FIRST + 4].hex(),
        "first_calculated_bytes": first.hex(),
        "first_match": first == main[FIRST:FIRST + 4],
        "final_stored_bytes": main[FINAL:FINAL + 4].hex(),
        "final_calculated_bytes": final.hex(),
        "final_match": final == main[FINAL:FINAL + 4],
        "crc_through_first": f"0x{zlib.crc32(main[:FIRST + 4]):08X}",
        "crc_before_final": f"0x{extended_crc:08X}",
        "sum_plus_final": f"0x{total:08X}",
        "extended_crc_match": extended_crc == EXTENDED_CRC_RESIDUE,
    }


def validate_subrange(binary, layout):
    start, inclusive_end = struct.unpack(
        "<II", read_mapped(binary, layout, SUBRANGE_DESCRIPTOR, 8))
    end = inclusive_end + 1
    _, _, main_start, main_end = layout[0]
    if start % 2 or end % 2 or not main_start <= start < end - 4 < main_end or end > main_end:
        raise ValueError(f"Invalid stock subrange [{start:#x}, {end:#x})")
    field = end - 4
    prefix_sum = sum16(read_mapped(binary, layout, start, field - start))
    stored = read_mapped(binary, layout, field, 4)
    derived = ((SUM_RESIDUE - prefix_sum) & 0xFFFFFFFF).to_bytes(4, "little")
    return {
        "subrange_start": f"0x{start:08X}",
        "subrange_end_exclusive": f"0x{end:08X}",
        "subrange_field": f"0x{field:08X}",
        "subrange_stored_bytes": stored.hex(),
        "subrange_calculated_bytes": derived.hex(),
        "subrange_match": stored == derived,
    }


def validation_rows(directory):
    for identifier in IDS:
        binary, layout, record = package_record(
            directory, identifier, VERSION, ("main", "descriptor"))
        start, end, _, _ = layout[0]
        yield {
            "identifier": record["identifier"],
            "version": record["version"],
            "variant": record["variant"],
            "gearbox": record["gearbox"],
            "market": record["market"],
            "dependency": record["dependency"],
            "binary_sha256": record["binary_sha256"],
            "xml_sha256": record["xml_sha256"],
            **validate_main(binary[start:end]),
            **validate_subrange(binary, layout),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=Path("bmw-ecu-archive/psdzdata/swe/swfl"))
    parser.add_argument("--csv", type=Path, help="Write validation evidence only, not a calibration")
    args = parser.parse_args()
    rows = list(validation_rows(args.swfl))
    if args.csv:
        with args.csv.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    failed = [row["identifier"] for row in rows
              if not (row["first_match"] and row["final_match"] and row["extended_crc_match"]
                      and row["subrange_match"])]
    if failed:
        print("Tail-field validation failed: " + ", ".join(failed), file=sys.stderr)
        return 1
    print(f"Matched both main tail fields and the subrange field in all {len(rows)} stock packages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
