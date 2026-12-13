#!/usr/bin/env python3
"""Replay the traced S55 state decision and fixed-point steps on stock SWFLs."""

import argparse
import csv
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from struct import unpack

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.swfl.compare_s55_swfl import package_layout


TABLES = {
    False: (0x801A5C62, 0x801A5D82, 0x801A66E8, 0x801A65C8),
    True: (0x801A5BD2, 0x801A5CF2, 0x801A6658, 0x801A6538),
}
ROLES = ("lower", "upper", "state1", "state2")
CONTROLS = ("260a", "260b", "38a8", "38aa", "260c", "260d", "38ac", "38ae", "4911", "4913")
CLASSIFIER = 0x801D01C8
EU6_PATH_CONTROLS = ("260a", "38a8", "260b", "38aa", "4911", "38b0")


def selector_bit(curve, table, flag7, flag8, byte_input, word_input):
    """Replay 802CBB82..BBD6 and its lower-bracket lookups, not flag production."""
    if not 0 <= byte_input <= 255 or not 0 <= word_input <= 65535:
        raise ValueError("Expected unsigned-byte and unsigned-halfword selector inputs")
    if len(curve) != 18 or curve[:2] != b"\x08\0":
        raise ValueError("Expected the eight-knot byte selector curve")
    if len(table) != 36 or table[:2] != b"\x02\x08":
        raise ValueError("Expected the 2x8 byte selector table")
    xs, ys = tuple(table[2:4]), unpack("<8H", table[4:20])
    knots = tuple(curve[2:10])
    if any(a >= b for axis in (knots, xs, ys) for a, b in zip(axis, axis[1:])):
        raise ValueError("Expected strictly ascending selector axes")
    source = bool(curve[10 + max(0, bisect_right(knots, byte_input) - 1)]) if flag7 or flag8 else 0
    row = max(0, bisect_right(xs, source) - 1)
    column = max(0, bisect_right(ys, word_input) - 1)
    return table[20 + row * 8 + column] & 1


def update_enable_latch(previous, e, f, s, control, reference, threshold):
    """Replay 802CCEBE..CF26 after E.bit1 is updated; preserve a held raw byte."""
    if any(not 0 <= value <= 255 for value in (previous, e, f, s)):
        raise ValueError("Expected latch and status bytes")
    if any(not -32768 <= value <= 32767 for value in (control, reference, threshold)):
        raise ValueError("Expected signed-halfword comparison inputs")
    reset = not e & 2 or (not s & 8 and control - reference < threshold)
    set_request = e & 2 and (f & 32 or e & 8 or s & 8)
    value = 0 if reset else 1 if set_request else previous
    return value, bool(value)


def signed_source_to_code(raw):
    if not 0 <= raw <= 255:
        raise ValueError("Expected a source byte")
    return 200 if raw >= 128 else raw


def normalize_index(code, mode, mask, substitution=(9, 9)):
    """Replay the normalizer and assumed substitution, not the later forced override."""
    if any(not 0 <= value <= 255 for value in (code, mode, mask, *substitution)):
        raise ValueError("Expected byte inputs")
    if code >= 200:
        index = min((code + 65) & 255, 9)
    else:
        shift = (-mode) & 63
        shift = shift - 64 if shift >= 32 else shift
        shifted = mask >> -shift if shift < 0 else mask << shift
        index = 0 if shifted & 1 else min(code, 8)
    return substitution[1] if index == substitution[0] else index


def classifier_windows(record):
    return tuple((unpack("<H", record[24 + 12 * i:26 + 12 * i])[0],
                  unpack("<H", record[18 + 12 * i:20 + 12 * i])[0])
                 for i in range(7))


def classify_ratio(ratio, previous, windows, numerator, fallback_threshold, force_one=False):
    """Closed windows; retain a matching previous bucket, otherwise first match."""
    matches = [i for i, (low, high) in enumerate(windows, 1) if low <= ratio <= high]
    if previous in matches:
        return previous
    if matches:
        return matches[0]
    return 1 if force_one else 0 if numerator >= fallback_threshold else 3


def read_mapped(binary, spans, address, size):
    for start, _, target, end in spans:
        if target <= address and address + size <= end:
            offset = start + address - target
            return binary[offset:offset + size]
    raise ValueError(f"Range {address:#x}+{size:#x} is not fully mapped")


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


def dynamic_step_factor(enabled, mask, state, mode, numerator, mode3_byte, other_byte):
    """Replay the supplied-input factor branches, including the 16-bit extraction."""
    if state not in (1, 2, 3):
        raise ValueError("Expected state 1, 2 or 3")
    if any(not 0 <= value <= 255 for value in (mask, mode, mode3_byte, other_byte)):
        raise ValueError("Expected byte factor inputs")
    if not 0 <= numerator <= 255:
        raise ValueError("Expected the earlier unsigned-byte lookup result")
    if not enabled or not mask & (1 << (state - 1)):
        return 16
    return min(255, ((numerator * (mode3_byte if mode == 3 else other_byte)) >> 7) & 65535)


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
        tables[address] = read_mapped(binary, spans, address, 144)
    return tables


def evidence_rows(directory):
    """Compact exhaustive byte-domain mapping plus conditional classifier windows."""
    for identifier in CONTROLS:
        binary, _, spans = package_layout(directory, identifier)
        mask = read_mapped(binary, spans, 0x801AE962, 1)[0]
        substitution = tuple(read_mapped(binary, spans, 0x801A74BC, 2))
        record = read_mapped(binary, spans, CLASSIFIER, 0x66)
        if record[4:7] != b"\0\0\0" or record[0x64] != 0:
            raise ValueError(f"{identifier}: stock classifier gates changed; review path assumptions")
        gearbox = "manual" if identifier in ("260a", "38a8", "260c", "38ac") else "DKG"
        variant = "CSL" if identifier in ("4911", "4913") else (
            "Competition" if identifier in ("38a8", "38aa", "38ac", "38ae") else "Base")
        market = "EU6" if identifier in ("260a", "260b", "38a8", "38aa", "4911") else "US"
        identity = dict(package=identifier, version="029.040.254", program="1a84-029.040.001",
                        gearbox=gearbox, variant=variant, market=market,
                        package_sha256=sha256(binary).hexdigest())
        # All 256 modes are covered by these two classes for the observed stock mask.
        if mask != 8 or substitution != (9, 9):
            raise ValueError(f"{identifier}: stock normalization changed; review mode classes")
        for mode, condition in ((0, "mode_low6!=3"), (3, "mode_low6=3")):
            first = 0
            for last in range(256):
                index = normalize_index(signed_source_to_code(first), mode, mask, substitution)
                if last < 255 and normalize_index(
                        signed_source_to_code(last + 1), mode, mask, substitution) == index:
                    continue
                yield dict(identity, producer="signed-source-domain", condition=condition,
                           source_first=first, source_last=last,
                           converted_code=signed_source_to_code(first) if first >= 128 else "unchanged",
                           output_index=index, confidence="normalizer only; forced override excluded; not live reachability",
                           evidence="80148998;80379230;802EA23C-286;802CBA5E-82")
                first = last + 1
        for bucket, (low, high) in enumerate(classifier_windows(record), 1):
            yield dict(identity, producer="ratio-window", condition=(
                f"default a9; normal source selected; raw ratio in [{low},{high}]; "
                "previous matching bucket retained, otherwise first matching window"),
                source_first=bucket, source_last=bucket, converted_code=bucket,
                output_index=normalize_index(bucket, 0, mask, substitution),
                confidence=("conditional normalizer output; forced override excluded; "
                            "mode_low6!=3; physical reachability unproven"),
                evidence="801D01C8;803105C4-803106EE;803107A0-803107E4")


def object_rows(directory):
    tables = {identifier: load_tables(directory, identifier) for identifier in CONTROLS}
    for bit, addresses in TABLES.items():
        for role, address in zip(ROLES, addresses):
            csl, manual = (tables[key][address] for key in ("4911", "260a"))
            cs, hg = (unpack("<60h", obj[24:]) for obj in (csl, manual))
            changed = [sum(cs[row * 10 + index] != hg[row * 10 + index]
                           for row in range(6)) for index in range(10)]
            same = csl == manual
            yield dict(address=f"0x{address:08X}", end=f"0x{address + 143:08X}",
                       selector_bit4=int(bit), role=role, manual="260a/029.040.254/Base/manual/EU6",
                       donor="4911/029.040.254/CSL/DKG/EU6", program="1a84-029.040.001",
                       axes_equal=csl[:24] == manual[:24], changed_cells=sum(changed),
                       changed_cells_by_index=";".join(f"{i}:{n}" for i, n in enumerate(changed)),
                       identical_to_CSL=";".join(key for key in CONTROLS
                                                if tables[key][address] == csl),
                       contexts="0..6 normal;7 ratio-zero candidate;8 external;9 negative;mode may force0",
                       interpolation_coverage="all six first-axis rows; exact integer second-axis knots0..9",
                       disposition="CSL-retention candidate" if same else "unresolved",
                       rationale=("manual and CSL complete objects byte-identical; no transfer needed"
                                  if same else "differences affect shared indices; no required donor established"),
                       dependencies="selector;enable;pre-update comparison;reset;gains;limits;consumer",
                       unresolved=("runtime source/mode;RAM type/coding;packed-state freshness;"
                                   "enable latch initialization;physical units;final control and monitor identity"),
                       evidence=("priority-index-reachability.csv;priority-path-predicates.csv;"
                                 "S55_manual_CS_gap_analysis.md"))


def path_rows(directory):
    """Prove stock selector parity over factorized domains, not live activation."""
    for identifier in EU6_PATH_CONTROLS:
        binary, _, spans = package_layout(directory, identifier)
        curve = read_mapped(binary, spans, 0x801A72E2, 18)
        table = read_mapped(binary, spans, 0x801A53B8, 36)
        axes = unpack("<8H", table[4:20])
        curve_one = curve[10:] == b"\x01" * 8
        rows_have_constant_parity = (
            all(not value & 1 for value in table[20:28])
            and all(value & 1 for value in table[28:36])
        )
        if not curve_one or not rows_have_constant_parity:
            raise ValueError(f"{identifier}: stock selector simplification no longer holds")
        # Every first-axis input and every second-axis bucket, including both clamps.
        for flag7, flag8 in ((0, 0), (0, 1), (1, 0), (1, 1)):
            for byte_input in range(256):
                for word_input in (0, *axes, 65535):
                    if selector_bit(curve, table, flag7, flag8, byte_input,
                                    word_input) != bool(flag7 or flag8):
                        raise ValueError(f"{identifier}: selector replay disagrees with parity proof")
        yield dict(
            package=identifier, version="029.040.254", program="1a84-029.040.001",
            gearbox="manual" if identifier in ("260a", "38a8") else "DKG",
            variant={"260a": "Base", "260b": "Base", "38a8": "Competition",
                     "38aa": "Competition", "4911": "CSL", "38b0": "GTS"}[identifier],
            market="EU6", package_sha256=sha256(binary).hexdigest(),
            curve_address="0x801A72E2", curve_hex=curve.hex(),
            selector_table_address="0x801A53B8", selector_table_hex=table.hex(),
            enable_mask_address="0x80188626",
            enable_mask=f"0x{unpack('<H', read_mapped(binary, spans, 0x80188626, 2))[0]:04X}",
            selector_bit4="bool([a0+4B7] or [a0+4B8]); outputs00,01,10,11=0,1,1,1",
            coverage="all256 curve inputs;both lookup rows;all8 unsigned-word-axis buckets and clamps",
            confidence="conditional stock-byte proof;coding,packed-state freshness and live flags unproven",
            evidence="802CBB82-802CBBD6;80288B04;80288208;802EA452;S55_manual_CS_gap_analysis.md",
        )


def write_evidence(directory, output):
    rows_by_name = {
        "priority-index-reachability.csv": list(evidence_rows(directory)),
        "priority-object-decisions.csv": list(object_rows(directory)),
        "priority-path-predicates.csv": list(path_rows(directory)),
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in rows_by_name.items():
        with (output / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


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
    parser.add_argument("--swfl", type=Path, default=Path("bmw-ecu-archive/psdzdata/swe/swfl"))
    parser.add_argument("--compare", action="store_true", help="Report unapproved offline table choices")
    parser.add_argument("--evidence-dir", type=Path, help="Write read-only index, object and path CSV reports")
    args = parser.parse_args()
    if args.evidence_dir:
        write_evidence(args.swfl, args.evidence_dir)
        return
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
