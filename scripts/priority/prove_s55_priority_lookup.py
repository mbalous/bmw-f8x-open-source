#!/usr/bin/env python3
"""Exhaustively compare priority lookups and one-step state in a bounded model."""

import argparse
import csv
from array import array
from functools import lru_cache
from itertools import product
from pathlib import Path
from struct import unpack

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.priority.compare_s55_priority_variants import compare_variants
from scripts.swfl.compare_s55_swfl import package_layout
from scripts.priority.replay_s55_priority_tables import (
    ROLES, TABLES, bracket, load_tables, read_mapped, sat16, select_state,
)


MIN16, MAX16 = -32768, 32767
TOTAL_TRIPLES = 65536 * 256 * 65536
NORMALIZED_TRIPLES = 65536 * 10 * 65536


@lru_cache(maxsize=None)
def brackets(axis):
    return tuple(bracket(axis, x) for x in range(MIN16, MAX16 + 1))


def decode_table(data):
    nx, ny, *values = unpack("<BB6h10B60h", data)
    axis, columns, cells = tuple(values[:6]), tuple(values[6:16]), tuple(values[16:])
    if (nx, ny) != (6, 10) or columns != tuple(range(10)):
        raise ValueError("Expected 6x10 table with byte knots 0..9")
    if any(a >= b for a, b in zip(axis, axis[1:])):
        raise ValueError("Expected strictly ascending signed axis")
    if any(abs(cells[i + 10] - cells[i]) > 32768 for i in range(50)):
        raise ValueError("Cell difference may overflow the signed 32-bit interpolation product")
    return axis, cells


def column_values(data, column):
    if not 0 <= column < 10:
        raise ValueError("Expected stock second-axis knot 0..9")
    axis, cells = decode_table(data)
    result = array("h")
    for row, fraction in brackets(axis):
        first = cells[row * 10 + column]
        if fraction:
            difference = cells[(row + 1) * 10 + column] - first
            magnitude = abs(difference) * fraction // 65536
            first += -magnitude if difference < 0 else magnitude
        result.append(first)
    return result


def difference_intervals(left, right):
    if len(left) != 65536 or len(right) != 65536:
        raise ValueError("Expected the complete signed-halfword axis domain")
    ranges, start, count, witness = [], None, 0, None
    for index, (a, b) in enumerate(zip(left, right)):
        x = index + MIN16
        if a != b:
            if start is None:
                start = x
            count += 1
            if witness is None:
                witness = (x, a, b)
        elif start is not None:
            ranges.append((start, x - 1))
            start = None
    if start is not None:
        ranges.append((start, MAX16))
    return ranges, count, witness


def state_difference_intervals(low_a, high_a, low_b, high_b):
    """Exact disjoint signed-prior intervals where the two states differ."""
    ranges = []
    for start, end in (
        (min(low_a, low_b), max(low_a, low_b) - 1),
        (max(low_a, low_b, min(high_a, high_b)), max(high_a, high_b) - 1),
    ):
        start, end = max(MIN16, start), min(MAX16, end)
        if start <= end:
            ranges.append((start, end))
    return ranges


def integrate_step(accumulator, step, additive, lower, upper):
    """Model 802CDB6A..9E given the already-selected signed final step."""
    if any(not MIN16 <= value <= MAX16
           for value in (accumulator, step, additive, lower, upper)):
        raise ValueError("Expected signed-halfword integration inputs")
    updated = sat16(accumulator + step + additive)
    return updated, min(upper, max(lower, updated))


def integrate_trajectory(accumulator, frames):
    """Repeat the enabled integration fragment with supplied post-limit steps."""
    outputs = []
    for step, additive, lower, upper in frames:
        accumulator, comparison = integrate_step(accumulator, step, additive, lower, upper)
        outputs.append((accumulator, comparison))
    return outputs


def state_difference_count(base_low, base_high, alt_low, alt_high, columns):
    count, normalized_count, witness = 0, 0, None
    for column in columns:
        weight = 247 if column == 9 else 1
        for offset, (la, ha, lb, hb) in enumerate(zip(
                base_low[column], base_high[column], alt_low[column], alt_high[column])):
            if la == lb and ha == hb:
                continue
            ranges = state_difference_intervals(la, ha, lb, hb)
            changed = sum(end - start + 1 for start, end in ranges)
            count += weight * changed
            normalized_count += changed
            if witness is None and ranges:
                previous = ranges[0][0]
                witness = (offset + MIN16, column, previous, select_state(previous, la, ha),
                           select_state(previous, lb, hb))
    return count, normalized_count, witness


def encode_ranges(ranges):
    return ";".join(f"{start}:{end}" for start, end in ranges)


def lookup_row(candidate, role, column, base, alternative):
    ranges, count, witness = difference_intervals(base, alternative)
    x, old, new = witness if witness else ("", "", "")
    return dict(candidate=candidate, role=role, y_first=column,
                y_last=255 if column == 9 else column,
                x_difference_intervals=encode_ranges(ranges),
                different_axis_pairs_y0_9=count,
                different_axis_pairs=count * (247 if column == 9 else 1),
                witness_x=x, baseline_value=old, candidate_value=new)


def state_row(candidate, changed_roles, result):
    count, normalized_count, witness = result
    x, y, previous, old, new = witness if witness else ("", "", "", "", "")
    return dict(candidate=candidate, changed_roles=changed_roles,
                differing_input_triples=count, total_input_triples=TOTAL_TRIPLES,
                differing_triples_y0_9=normalized_count,
                total_triples_y0_9=NORMALIZED_TRIPLES,
                witness_x=x, witness_y=y, witness_previous=previous,
                baseline_state=old, candidate_state=new)


def common_state_step_witness(baseline, alternative, columns, roles):
    """Find a same-state raw-step difference under arbitrary shared gains."""
    for column in columns:
        for offset, values in enumerate(zip(
                baseline["lower"][column], baseline["upper"][column],
                alternative["lower"][column], alternative["upper"][column],
                baseline["state1"][column], alternative["state1"][column],
                baseline["state2"][column], alternative["state2"][column])):
            low_a, high_a, low_b, high_b, one_a, one_b, two_a, two_b = values
            if "state1" in roles and one_a != one_b and min(low_a, low_b) > MIN16:
                return offset + MIN16, column, MIN16, 1, one_a, one_b
            previous = max(low_a, low_b)
            if ("state2" in roles and two_a != two_b and
                    previous < min(high_a, high_b)):
                return offset + MIN16, column, previous, 2, two_a, two_b
    return None


def step_row(candidate, witness):
    x, y, previous, state, old, new = witness if witness else ("", "", "", "", "", "")
    return dict(candidate=candidate,
                result="witness" if witness else "no same-state raw-step difference",
                witness_x=x, witness_y=y, witness_previous=previous, shared_state=state,
                baseline_raw_step=old, candidate_raw_step=new,
                gain=64 if witness else "", gain_table_byte_input=11 if witness else "",
                scale_factor=16 if witness else "",
                condition="CSL companion input 11; factor default path; reachability unproven"
                if witness else "same-state comparison with equal gains and factors")


def verify_gain_witness(directory, identifier="4911"):
    binary, _, spans = package_layout(directory, identifier)
    for address in (0x801A5738, 0x801A5696):
        data = read_mapped(binary, spans, address, 162)
        if data[:2] != bytes((8, 16)):
            raise ValueError(f"{address:#x}: unexpected companion-table dimensions")
        x_axis = unpack("<8h", data[2:18])
        y_axis = data[18:34]
        if (any(a >= b for a, b in zip(x_axis, x_axis[1:]))
                or any(a > b for a, b in zip(y_axis, y_axis[1:]))
                or y_axis[10:13] != bytes((10, 11, 12))
                or any(data[34 + row * 16 + 11] != 64 for row in range(8))):
            raise ValueError(f"{address:#x}: companion gain-64 witness does not hold")


def analyze(directory):
    _, _, conflicts = compare_variants(directory)
    verify_gain_witness(directory)
    csl, manual = (load_tables(directory, identifier) for identifier in ("4911", "260a"))
    addresses = dict(zip(ROLES, TABLES[True]))
    for address in addresses.values():
        if csl[address][:24] != manual[address][:24]:
            raise ValueError(f"{address:#x}: axes differ between selected packages")
    baseline = {role: [column_values(csl[address], col) for col in range(10)]
                for role, address in addresses.items()}
    all_cells = {role: bytearray(csl[address]) for role, address in addresses.items()}
    for conflict in conflicts:
        role = conflict["role"]
        offset = int(conflict["object_offset"], 16)
        address = addresses[role]
        all_cells[role][offset:offset + 2] = manual[address][offset:offset + 2]
    alternatives = {
        "all-conflict-cells": {role: [column_values(bytes(data), col) for col in range(10)]
                               for role, data in all_cells.items()},
        "manual-tables": {role: [column_values(manual[address], col) for col in range(10)]
                          for role, address in addresses.items()},
    }

    lookup_rows, state_rows, step_rows = [], [], []
    for conflict in conflicts:
        role = conflict["role"]
        offset = int(conflict["object_offset"], 16)
        column = ((offset - 24) // 2) % 10
        address = addresses[role]
        data = bytearray(csl[address])
        data[offset:offset + 2] = manual[address][offset:offset + 2]
        changed = column_values(bytes(data), column)
        name = "cell-" + conflict["target"]
        lookup_rows.append(lookup_row(name, role, column, baseline[role][column], changed))
        if role in ("lower", "upper"):
            low, high = list(baseline["lower"]), list(baseline["upper"])
            (low if role == "lower" else high)[column] = changed
            result = state_difference_count(baseline["lower"], baseline["upper"],
                                            low, high, (column,))
        else:
            result = (0, 0, None)
        state_rows.append(state_row(name, role, result))
        if role in ("state1", "state2"):
            candidate_tables = dict(baseline)
            candidate_tables[role] = list(baseline[role])
            candidate_tables[role][column] = changed
            witness = common_state_step_witness(baseline, candidate_tables, (column,), (role,))
        else:
            witness = None
        step_rows.append(step_row(name, witness))

    for candidate, tables in alternatives.items():
        for role in ROLES:
            for col in range(10):
                lookup_rows.append(lookup_row(candidate, role, col,
                                              baseline[role][col], tables[role][col]))

    combined = alternatives["all-conflict-cells"]
    result = state_difference_count(baseline["lower"], baseline["upper"],
                                    combined["lower"], combined["upper"], range(10))
    state_rows.append(state_row("all-conflict-cells", ";".join(ROLES), result))
    step_rows.append(step_row("all-conflict-cells",
                              common_state_step_witness(baseline, combined, range(10),
                                                        ("state1", "state2"))))

    manual_tables = alternatives["manual-tables"]
    threshold_results = {}
    for low_manual, high_manual in product((False, True), repeat=2):
        threshold_results[low_manual, high_manual] = state_difference_count(
            baseline["lower"], baseline["upper"],
            (manual_tables if low_manual else baseline)["lower"],
            (manual_tables if high_manual else baseline)["upper"], range(10))
    for choices in product((False, True), repeat=4):
        chosen = [role for role, selected in zip(ROLES, choices) if selected]
        name = "tables-" + ("+".join(chosen) if chosen else "CSL")
        state_rows.append(state_row(name, ";".join(chosen),
                                    threshold_results[choices[0], choices[1]]))
        candidate_tables = {role: (manual_tables if selected else baseline)[role]
                            for role, selected in zip(ROLES, choices)}
        steps = [role for role in chosen if role in ("state1", "state2")]
        witness = (common_state_step_witness(baseline, candidate_tables, range(10), steps)
                   if steps else None)
        step_rows.append(step_row(name, witness))
    return lookup_rows, state_rows, step_rows


def write_report(directory, output):
    lookup_rows, state_rows, step_rows = analyze(directory)
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (("priority-formal-lookup.csv", lookup_rows),
                       ("priority-formal-state.csv", state_rows),
                       ("priority-formal-step-witnesses.csv", step_rows)):
        with (output / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=Path("bmw-ecu-archive/psdzdata/swe/swfl"))
    parser.add_argument("--output-dir", type=Path,
                        default=Path("research/differences/s55-manual-csl-evidence/priority"))
    args = parser.parse_args()
    write_report(args.swfl, args.output_dir)


if __name__ == "__main__":
    main()
