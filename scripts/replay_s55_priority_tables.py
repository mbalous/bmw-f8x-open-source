#!/usr/bin/env python3
"""Replay the traced S55 state decision and fixed-point steps on stock SWFLs."""

import argparse
from bisect import bisect_right
from pathlib import Path
from struct import unpack

from compare_s55_swfl import package_layout


TABLES = {
    False: (0x801A5C62, 0x801A5D82, 0x801A66E8, 0x801A65C8),
    True: (0x801A5BD2, 0x801A5CF2, 0x801A6658, 0x801A6538),
}
ROLES = ("lower", "upper", "state1", "state2")
CONTROLS = ("260a", "260b", "38a8", "38aa", "260c", "260d", "38ac", "38ae", "4911", "4913")


def divide(value, divisor):
    return (abs(value) // divisor) * (-1 if value < 0 else 1)


def sat16(value):
    return min(32767, max(-32768, value))


def bracket(axis, value):
    if value <= axis[0]:
        return 0, 0
    index = bisect_right(axis, value) - 1
    if index == len(axis) - 1:
        return index, 0
    return index, (value - axis[index]) * 65536 // (axis[index + 1] - axis[index])


def lookup(data, x, y):
    nx, ny, *values = unpack("<BB6h10B60h", data)
    if (nx, ny) != (6, 10):
        raise ValueError(f"Unexpected table dimensions: {nx} x {ny}")
    xs, ys, cells = values[:6], values[6:16], values[16:]
    if any(a >= b for axis in (xs, ys) for a, b in zip(axis, axis[1:])):
        raise ValueError("Expected strictly ascending stock axes")
    i, fx = bracket(xs, x)
    j, fy = bracket(ys, y)

    def row(k):
        start = k * ny + j
        left = cells[start]
        if not fy:
            return left
        return left + divide((cells[start + 1] - left) * (fy >> 1), 32768)

    left = row(i)
    if not fx:
        return left
    return left + divide((row(i + 1) - left) * fx, 65536)


def select_state(value, low, high):
    """Replay table-selected state only; downstream status-bit propagation is not modeled."""
    return 1 if value < low else 2 if value < high else 3


def scaled_step(cell, companion, scale):
    return sat16(divide(sat16(divide(cell * companion, 64)) * scale, 16))


def update_control(previous, previous_state, thresholds, step, lower, upper,
                   floor, *, enabled=True, reset=None, additive=0):
    """Replay the integration and publication landmarks, not their upstream gates."""
    if not enabled:
        return previous_state, upper, upper, None
    state = select_state(previous[0], *thresholds)
    accumulator = previous[1] if reset is None else reset
    accumulator = sat16(accumulator + step + additive)
    bounded = min(upper, max(lower, accumulator))
    return state, accumulator, bounded, max(floor, bounded)


def load_tables(directory, identifier):
    binary, _, spans = package_layout(directory, identifier)
    tables = {}
    for address in {address for group in TABLES.values() for address in group}:
        for start, _, target, end in spans:
            if target <= address and address + 144 <= end:
                offset = start + address - target
                tables[address] = binary[offset:offset + 144]
                break
        else:
            raise ValueError(f"{identifier}: table {address:#x} is not fully mapped")
    return tables


def compare_objects(csl, manual, bit, x, y, previous, *, enabled=True, upper=1000):
    """Evaluate complete table choices under held-equal inputs; no payload is written."""
    for label, replacements in [
        ("CSL", ()), *((role, (role,)) for role in ROLES), ("all-four", ROLES),
    ]:
        low, high, cell1, cell2 = (
            lookup((manual if bit and role in replacements else csl)[address], x, y)
            for role, address in zip(ROLES, TABLES[bit])
        )
        state = select_state(previous, low, high) if enabled else None
        # Unit gains, zero additive and floor, no reset, equal prior accumulator.
        step = scaled_step((cell1, cell2)[state - 1], 64, 16) if state in (1, 2) else None
        published = (update_control((previous, previous), 1, (low, high), step, 0, upper, 0)[3]
                     if step is not None else None)
        yield label, low, high, state, step, published


def report_comparison(directory):
    tables = {identifier: load_tables(directory, identifier) for identifier in CONTROLS}
    csl, manual = tables["4911"], tables["260a"]
    print("package role address axes_equal_to_CSL cells_different_from_CSL identical_whole_objects")
    for identifier, objects in tables.items():
        for bit, addresses in TABLES.items():
            for role, address in zip(ROLES, addresses):
                obj, ref = objects[address], csl[address]
                changed = sum(a != b for a, b in zip(unpack("<60h", obj[24:]),
                                                      unpack("<60h", ref[24:])))
                identical = ",".join(key for key, other in tables.items() if other[address] == obj)
                print(identifier, f"{role}/bit4={int(bit)}", hex(address),
                      obj[:24] == ref[:24], changed, identical)
    print("bit4 enabled x y prior cap case lower upper state raw_step published")
    for bit, enabled, x, y, prior, cap in (
        (True, True, 1200, 6, 100, 1000),
        (True, True, 1600, 5, 330, 1000),
        (True, True, 1600, 5, -200, 1000),
        (True, True, 1600, 5, 100, 1000),
        (True, True, 1600, 5, 100, 120),
        (False, True, 1600, 5, 100, 1000),
        (True, False, 1600, 5, 100, 1000),
    ):
        for result in compare_objects(csl, manual, bit, x, y, prior, enabled=enabled, upper=cap):
            print(int(bit), int(enabled), x, y, prior, cap, *result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=Path("bmw/swe/swfl"))
    parser.add_argument("--compare", action="store_true", help="Report unapproved offline table choices")
    args = parser.parse_args()
    if args.compare:
        report_comparison(args.swfl)
        return
    print("package bit4 axis1 axis2 lower upper state1_cell state2_cell state_at_100 state_at_330")
    for identifier in ("260a", "260b", "4911"):
        tables = load_tables(args.swfl, identifier)
        for bit, addresses in TABLES.items():
            for x, y in ((1200, 6), (1600, 5), (1400, 5)):
                low, high, cell1, cell2 = (lookup(tables[a], x, y) for a in addresses)
                print(identifier, int(bit), x, y, low, high, cell1, cell2,
                      select_state(100, low, high), select_state(330, low, high))


if __name__ == "__main__":
    main()
