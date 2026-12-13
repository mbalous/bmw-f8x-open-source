#!/usr/bin/env python3
"""Compare stock HG/CSL at common raw inputs and record whole-group decisions."""

import argparse
import json
from itertools import product
from pathlib import Path
from struct import calcsize, unpack

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.transfer.audit_s55_manual_csl import PINNED_PACKAGES, package_record, sha256
from scripts.transfer.classify_s55_object_bounds import EVIDENCE, ROOT, hx, mixed_rows, slice_stock, stock
from scripts.priority.replay_s55_priority_tables import read_mapped, sat16


# Offsets below are relative to 0x80000000. The decoder uses target addresses.
GROUPS = {
    "torque-request-and-load": (
        "retain-260a",
        ((0x1887B6, 10, 8, "hhh"), (0x1A7BEE, 12, 10, "hBh"),
         (0x1A7D02, 12, 10, "hBh"), (0x1A84A4, 22, 0, "hh"),
         (0x196DC6, 12, 0, "hh"), (0x196FDA, 12, 0, "hh"),
         (0x1A802A, 12, 16, "hHh")),
        ((0x197060, 1), (0x197067, 1), (0x183E72, 2), (0x183E76, 2)),
        "Selector, inverse request, shifted axes and scheduled limiter inputs are not interchangeable.",
    ),
    "boost-offset-and-regulator": (
        "blocked",
        ((0x1A2312, 6, 6, "hHH"), (0x1AED86, 8, 0, "HH"),
         (0x1AF1DC, 12, 6, "hHh"), (0x1AF292, 14, 14, "hhh"),
         (0x1AF8A4, 12, 12, "hhH"), (0x1AFA84, 20, 16, "HHH")),
        ((0x1A230E, 4), (0x188388, 2), (0x1B0924, 1), (0x1B0927, 2), (0x1B092B, 1)),
        "Bounded output differs even with the same offset; reset, saturation, fallback and actuator envelope remain open.",
    ),
    "ignition-and-protection": (
        "retain-260a",
        ((0x1B541C, 20, 20, "hhb"), (0x1B3E76, 20, 10, "hhb"),
         (0x1B5B32, 20, 16, "hhb"), (0x1B5AD0, 6, 6, "hhh"),
         (0x1B37B0, 6, 6, "hhh"), (0x1B3812, 20, 16, "hhb"),
         (0x1B399C, 6, 6, "hhh"), (0x1B39FE, 20, 16, "hhb")),
        ((0x1B2F7C, 1),),
        "Zero gate skips the added offset, not the changed protection lookup; final spark and knock/thermal margins are open.",
    ),
    "cooling-target-and-selection": (
        "retain-260a",
        ((0x18AFAE, 4, 0, "hh"), (0x18AFC0, 4, 0, "hh"), (0x1B3216, 4, 0, "hB"),
         (0x1B31B4, 12, 0, "hB"), (0x1B3164, 4, 0, "HB"),
         (0x1B31E8, 6, 0, "HB"), (0x1B313E, 8, 0, "BB"),
         (0x1B36A4, 4, 0, "HB")),
        ((0x18AF58, 2), (0x18AFD0, 0x1A), (0x18B03E, 4),
         (0x1B35CD, 0x1F), (0x1B36A4, 0x1C)),
        "Offline allowlist review candidate only: the normal exit and bounded protection outputs are traced; retain stock.",
    ),
    "startup-fuel-catalyst-and-obd": (
        "retain-260a",
        ((0x1A1A80, 8, 8, "hhH"), (0x188324, 4, 0, "HH"),
         (0x19A4E6, 8, 8, "hhH"), (0x19A5CE, 6, 6, "hhH"),
         (0x19A588, 4, 6, "hHH")),
        ((0x1A229F, 1), (0x1A22A1, 1), (0x1A22A8, 1), (0x18834C, 2), (0x1849D4, 4)),
        "A changed start intermediate and signed clamp reach downstream state; diagnostic timing and EU6 behavior are not established.",
    ),
}

# Instruction anchors checked against stock, not Ghidra's inferred C types.
ANCHORS = {
    0x802AEA74: "d90fb40e8cf0acc0",
    0x802AEA8C: "0b0f80f7",
    0x802FCB10: "0b2f80f7",
    0x802FD264: "6dfc474f",
    0x802FD2E8: "0b0f80f7",
    0x802C41B4: "d9ff10c20cf06e17",
    0x802EC248: "6dfc85da",
    0x802F5EC6: "6dfce68bd9fffcd234c20cf06e0a",
    0x80265044: "6d01381a",
    0x802651D2: "d9ffbcaba801",
    0x8005FFD0: "10662680",
    0x80060008: "20682680",
    0x80266820: "82443c0f",
    0x80266824: "82543c0d",
    0x80266022: "d9ff0a0b88003f0f03008251",
    0x802664D6: "2804919001f83425",
    0x802664E2: "d9ff3e0bd9dd58ac09ffc008",
    0x802664FA: "420fbbf0ff0f0b0f90f1370f7040a80f5f041300",
    0x80266530: "820f2cc02cd0820f3421a80f0090",
    0x80264F18: "0800893015080c20",
    0x802650A6: "89288408",
    0x802650AC: "89228408",
    0x80265178: "339c21ffa4f23702502086af",
    0x8026518A: "e2f28c2373026a008f123e208fb13f00a220",
    0x8026603A: "d9ff0c0b608288008c207f0f050082000c402e4282400b10b0f5",
    0x80266242: "0b1fb0f1911000fd14e1",
    0x803542F8: "910000fcd9fff0330cf053ff20f0911000fd06ffd9ffe22a1b0fe2ffa80f",
    0x80354426: "910000fcd9fff0330cf053ff20f0911000fd06ffd9ffe22a1b0fe2ffa80f",
    0x80354600: "910000fcd9fff0330cf053ff20f0911000fd06ffd9ffe22a1b0fe2ffa80f",
    0x8025D14A: "6d00504a6d009a21",
    0x8025D17A: "6d00953e",
    0x80266260: "0b3290f1911000fdd9ff51ac280f",
    0x80234630: "280f911000fdd9ff52ac280f",
    0x8026164A: "8cf0",
    0x80261628: "d9eebe9bd9dd80abd9ccbc9b",
    0x80261650: "a2f43224",
    0x80261664: "09f5c008d9446c4c6d01fa43",
    0x802616B4: "d9441683911000cd6d01a637",
    0x802616F0: "6d01a443",
    0x80261908: "14300b0fb0f5",
    0x80261942: "0801e2100b0fb011",
    0x802619B6: "0b0fb0f13bf00f000b0f90f12c50",
    0x80261BB6: "2803",
    0x80261C7C: "2c30",
    0x80261CCC: "280f",
    0x80261CF6: "2802",
    0x80233DB4: "68206810",
    0x802610AE: "88000b0f20f6",
    0x8034DC54: "911000fdd9ffbcab8cf0910000fcd9ff0ac3a80f",
    0x80289E60: "54428f123ef08f0f1ff0122f8f0f3ff0a2f403548a22",
    0x802884F2: "94230b34800009218208a231303f88028cf1522fe20f4b1fa041",
    0x80288514: "6b10d0444242370250200090",
    0x80288624: "3ff4070001f200f609f27ff80090",
    0x80288654: "08020cf1522fe20f4b1fa041",
    0x80288668: "6b10d0444242370268200090",
    0x80283362: "6d0036056d003f05",
    0x80283DD2: "d9ffd2fa8cf0911000fdd9ffbcaba80f",
    0x80234536: "05cf16b8d9ffbcaba80f",
    0x8025BE2E: "d9ffbcab8cf0a2f0",
    0x802C3736: "6dfefe1a09cfc008e2f28f121ff0323fa80f",
    0x8024E2A8: "d9ff947488000b0f80f194c00b1fa0f10b0f20f6",
    0x8024E428: "6d0185c4",
    0x8024E43E: "6d01dac4e22f8f0f1f20",
    0x8024E45C: "6d016bc4",
    0x8024D2FC: "d9ff487b8cf0d90fc2cda80f",
    0x8012C346: "d5deb4903c03d5d6b490",
    0x8012B822: "05dfb4946f6f0383",
    0x800640F0: "82c53680",
    0x80061B4C: "62c53680",
    0x80062FD4: "04c13680",
    0x8036C582: "05df8cb46f0f080005dfa5846f0f0480",
    0x8036C562: "05df8cb46f0f080005dfa5846f0f0480",
    0x8036C104: "912000fd6df90b94",
    0x8022C402: "d9ff5b6c0cf0911000fdd9ff",
    0x802429D6: "d9ff5b6c0cf09110",
    0x802C41EA: "d90f18ae50ffa800",
    0x802EB280: "d90f18ae800d1b0d5fd009f9c008",
    0x802EC844: "d90f18ae09f0c008d90fd08e8fd02000",
    0x802EC2EE: "d9441c7f09ffc008",
    0x802EC326: "d94412af",
    0x802ECE8E: "d944a42fd90f41806dfc4ecf",
    0x802FCB1A: "ace0d9ff6dc80cf06e2d",
    0x8028FA34: "d9ff725c6f5f16000cf005c00ce8d90fb40e",
    0x802FD2D8: "b4c2d90faa0e",
    0x802F5F16: "6dfcbe8bd9fffcd234c20cf06e0a",
}


def data_pair(payloads, offset, length):
    data = slice_stock(payloads, 0x80000000 + offset, 0x80000000 + offset + length)
    return data["260a"], data["4911"]


def table(payloads, spec):
    offset, nx, ny, types = spec
    fmt = f"<{nx}{types[0]}" + (f"{ny}{types[1]}" if ny else "") + f"{nx * (ny or 1)}{types[-1]}"
    length = 2 + calcsize(fmt)
    pair = data_pair(payloads, offset, length)
    result = []
    for raw in pair:
        if raw[:2] != bytes((nx, ny)):
            raise ValueError(f"{offset:#x}: unexpected stock table header")
        fields = unpack(fmt, raw[2:])
        xs, ys = fields[:nx], fields[nx:nx + ny]
        keys = list(product(xs, ys)) if ny else [(x,) for x in xs]
        # Repeated or unsorted knots need the actual bracket/tie rule.
        ordered = all(a < b for axis in (xs, ys) for a, b in zip(axis, axis[1:]))
        cells = fields[nx + ny:]
        uniform = cells[0] if len(set(cells)) == 1 else None
        result.append((xs, ys, dict(zip(keys, cells, strict=True)) if ordered else None, uniform))
    first, second = result
    common = (sorted(first[2].keys() & second[2].keys())
              if first[2] is not None and second[2] is not None else None)
    changed = [key for key in common if first[2][key] != second[2][key]] if common is not None else []
    row = storage_row(offset, pair)
    row.update(
        layout=types, dimensions=[nx, ny] if ny else [nx],
        common_raw_knots=len(common) if common is not None else None,
        changed_at_common_raw_knots=len(changed) if common is not None else None,
        uniform_cells=[first[3], second[3]],
        first_changed_common_knot=(
            {"inputs": list(changed[0]), "outputs": [first[2][changed[0]], second[2][changed[0]]]}
            if changed else None),
    )
    return row, result


def storage_row(offset, pair):
    return {
        "start": hx(0x80000000 + offset),
        "end_exclusive": hx(0x80000000 + offset + len(pair[0])),
        "sha256_260a": sha256(pair[0]), "sha256_4911": sha256(pair[1]),
        "changed_bytes": sum(a != b for a, b in zip(*pair, strict=True)),
    }


def trunc_div(numerator, denominator):
    quotient = abs(numerator) // denominator
    return -quotient if numerator < 0 else quotient


def curve_value(curve, raw):
    xs, _, knots, _ = curve
    if raw <= xs[0]:
        return knots[(xs[0],)]
    for lo, hi in zip(xs, xs[1:]):
        if raw <= hi:
            first, last = knots[(lo,)], knots[(hi,)]
            return first + trunc_div((last - first) * (raw - lo), hi - lo)
    return knots[(xs[-1],)]


def cooling_paths(payloads, decoded):
    def common(offset, length):
        first, last = data_pair(payloads, offset, length)
        if first != last:
            raise ValueError(f"{offset:#x}: cooling context differs between stock controls")
        return first

    mapping = common(0x1B35CD, 15)
    ramp_step = unpack("<H", common(0x18B03E, 2))[0]
    gain = unpack("<H", common(0x18AF58, 2))[0]
    substitute = unpack("<h", common(0x18AFD2, 2))[0]
    reset_target = unpack("<h", common(0x18AFD6, 2))[0]
    common(0x1B30E6, 0x1BC)
    if (mapping[4], mapping[5]) != (3, 4):
        raise ValueError("Expected raw cooling selector 4/5 to map to code 3/4")
    if ramp_step == 0:
        raise ValueError("Expected the stock selector transition to progress")
    completed_ticks = (65535 + ramp_step - 1) // ramp_step
    high, companion = (decoded[offset] for offset in (0x18AFAE, 0x18AFC0))
    changed = [raw for raw in range(-32768, 32768)
               if curve_value(high[0], raw) != curve_value(high[1], raw)]
    if not changed:
        raise ValueError("Expected a cooling target difference")

    def witness(curves):
        targets = [curve_value(curve, 320) for curve in curves]
        errors = [sat16(10000 - target) for target in targets]
        # The witness starts with zero Q16 state at the scheduled consumer.
        updated = [error * gain for error in errors]
        if any(not -(1 << 31) <= value < 1 << 31 for value in updated):
            raise ValueError("Cooling witness outside the modeled no-saturation case")
        return dict(targets=targets, errors=errors, updated_q16_state=updated,
                    filtered_errors=[trunc_div(value, 65536) for value in updated],
                    accumulator_lookup_operands=[
                        curve_value(curve, error)
                        for curve, error in zip(decoded[0x1B3216], errors, strict=True)
                    ])

    code3 = witness(high)
    filter_state = [0, 0]
    delayed_reads = []
    for phase, targets in (
        ("prior_fixed_publication", [substitute] * 2),
        ("first_code3_read", code3["targets"]),
        ("second_code3_read", code3["targets"]),
        ("fixed_overwrite", [substitute] * 2),
        ("selector_reset", [reset_target] * 2),
    ):
        errors = [sat16(10000 - target) for target in targets]
        filter_state = [
            previous + (error - trunc_div(previous, 65536)) * gain
            for previous, error in zip(filter_state, errors, strict=True)
        ]
        if any(not -(1 << 31) <= value < 1 << 31 for value in filter_state):
            raise ValueError(f"{phase}: cooling filter witness outside the no-saturation case")
        delayed_reads.append(dict(phase=phase, targets=targets, errors=errors,
                                  q16_state=filter_state,
                                  filtered_errors=[trunc_div(q16, 65536) for q16 in filter_state]))
    code3_read = next(row for row in delayed_reads if row["phase"] == "second_code3_read")
    raw5_threshold = unpack("<h", common(0x18B00A, 2))[0]
    source5 = next(raw for raw in range(256) if (raw * 15 >> 1) - 480 >= raw5_threshold)
    exit_inputs = [(raw * 15 >> 1) - 480 for raw in (source5 - 1, source5)]
    old_targets_at_exit_input = [curve_value(curve, exit_inputs[1]) for curve in high]
    exit_targets = [curve_value(curve, exit_inputs[1]) for curve in companion]
    protection_map = common(0x1B3278, 12)
    weights = common(0x1B326C, 12)
    flash_selector2 = common(0x1B3295, 1)[0]
    bound, scale = (curve_value(decoded[offset][0], 120)
                    for offset in (0x1B3164, 0x1B31E8))

    def protection(raw, errors, filtered, previous, competing=0):
        state = [
            min(bound << 16, max(0, q16 + error * curve_value(decoded[0x1B3216][0], error)))
            for error, q16 in zip(errors, previous, strict=True)
        ]
        aggregate = [
            min(255, max(competing, q16 >> 16,
                         (weights[raw - 1] * curve_value(decoded[0x1B31B4][0], result)) >> 5))
            for q16, result in zip(state, filtered, strict=True)
        ]
        selector = protection_map[raw - 1]
        if selector == 1:
            selected = aggregate
        elif selector == 2:
            selected = [flash_selector2] * 2
        else:
            raise ValueError(f"Unreviewed protection selector: {selector}")
        scaled = selected if raw in (6, 8, 9) else [(value * scale) >> 8 for value in selected]
        return dict(selector=selector, accumulator_q16=state, aggregate=aggregate,
                    selected=selected, scaled=scaled,
                    published=[curve_value(decoded[0x1B313E][0], value) for value in scaled])

    entry_protection = protection(4, code3_read["errors"], code3_read["filtered_errors"], [0, 0])
    filter_state = code3_read["q16_state"]
    accumulator = entry_protection["accumulator_q16"]
    prior_targets = code3_read["targets"]
    ramp_reads = []
    for tick in range(1, completed_ticks + 2):
        errors = [sat16(10000 - target) for target in prior_targets]
        filter_state = [
            previous + (error - trunc_div(previous, 65536)) * gain
            for previous, error in zip(filter_state, errors, strict=True)
        ]
        filtered = [trunc_div(q16, 65536) for q16 in filter_state]
        active = 4 if tick < completed_ticks else 5
        terms = protection(active, errors, filtered, accumulator)
        accumulator = terms["accumulator_q16"]
        blend = curve_value(decoded[0x1B36A4][0], tick * ramp_step) if active == 4 else 0
        if active == 4 and blend not in (0, 255):
            raise ValueError(f"Unreviewed intermediate exit ramp blend on tick {tick}: {blend}")
        publication = exit_targets if active == 5 or blend == 255 else old_targets_at_exit_input
        ramp_reads.append(dict(tick=tick, targets=prior_targets, errors=errors,
                               filtered_errors=filtered, publication=publication,
                               blend_byte=blend, protection=terms))
        prior_targets = publication
    post_commit = ramp_reads.pop()
    before_post_commit = ramp_reads[-1]["protection"]["accumulator_q16"]

    return dict(
        decision="retain-260a", raw_selector_map_prefix=list(mapping),
        code3_lookup_domain=dict(inputs=65536, changed=len(changed),
                                 first_changed=changed[0], last_changed=changed[-1]),
        transition=dict(initial_active=1, requested=4, initial_timer=0, ramp_step=ramp_step,
                        invocations_to_commit_pending_4=completed_ticks, mapped_code_after_commit=mapping[4],
                        assumes_request_held=True),
        scheduled_reader=dict(
            inputs=dict(curve_input=320, minuend=10000, initial_q16_state=0, gain=gain),
            assumes_reader_branch_runs=True,
            assumes_prior_invocation_published_target_and_no_intervening_write=True,
            code3=code3, code4_control=witness(companion),
        ),
        bounded_delayed_reads=dict(
            variant_order=["260a", "4911 curve only"],
            phases=delayed_reads,
            boundary="Ordered instruction slices with a supplied common minuend and initial filter state; not a scheduler.",
            below_threshold_control="Request 0 retains active raw 4.",
        ),
        normal_exit=dict(
            raw5_threshold_address="0x8018B00A", raw5_threshold=raw5_threshold,
            source_byte="C0003CF0", adjacent_source_values=[source5 - 1, source5],
            adjacent_scaled_inputs=exit_inputs, initial_active=4, requested=5,
            invocations_to_commit=completed_ticks, mapped_target_code=mapping[5],
            ramp_reads=ramp_reads,
            first_post_commit_read={key: post_commit[key] for key in ("targets", "errors", "filtered_errors")},
        ),
        protection_witnesses=dict(
            axis_input=120, accumulator_bound=bound, scale=scale,
            second_code3_read=entry_protection,
            post_exit=post_commit["protection"],
            competing_c59f_200=protection(
                5, post_commit["errors"], post_commit["filtered_errors"], before_post_commit, 200),
            supplied_raw6_control=protection(
                6, post_commit["errors"], post_commit["filtered_errors"], before_post_commit),
            boundary="Other terms supplied, equal mapped selectors, no negative branch, no scheduler.",
        ),
        other_target_writers=dict(
            adjacent_call_substitutes_stock_halfword=substitute,
            sensor_path_copies="signed halfword C00002D6",
            reset_selector=11,
            scheduler_partition=dict(
                mode_gate="D0000ACC.bit0 == 1 && D0000A25.bit0 == 0",
                normal_task="0x800640F0 -> 0x8036C582 -> 0x8036C1C2 -> 0x8025D13C",
                alternate_task="0x80061B4C -> 0x8036C562 -> 0x80283318 -> 0x80283362 (skipped in normal mode)",
                startup_seeder_task="0x80062FD4 -> 0x8036C104 -> 0x8029E91E -> 0x80234532",
                normal_c59b_consumers=["0x8022C402", "0x802429D6"],
            ),
        ),
        limitations=[
            "Bounded stock branch witnesses, not a proof of actual selector or interrupt timing.",
            "The selected path changes controller state; physical output, thermal margins and EU6/OBD equivalence remain unproven.",
        ],
    )


def cooling_selector_compatibility(payloads, decoded):
    curve_start, curve_end = 0x8018AFAE, 0x8018AFC0
    windows = ((curve_end, 0x8018B042), (0x801B35CD, 0x801B371D),
               (0x8018AF58, 0x8018AF5A), (0x8018AF4E, 0x8018AF7C),
               (0x801B3058, 0x801B32A2))
    equal_windows = []
    for start, end in windows:
        variants = slice_stock(payloads, start, end)
        if len(set(variants.values())) != 1:
            raise ValueError(f"{hx(start)}: cooling selector/controller neighborhood differs")
        equal_windows.append(dict(start=hx(start), end_exclusive=hx(end),
                                  sha256=sha256(variants["260a"])))
    curves = slice_stock(payloads, curve_start, curve_end)
    if any(curves[key] != curves["260a"] for key in ("38a8", "260b", "38aa")):
        raise ValueError("Expected all four non-CSL cooling curves to match")
    threshold = unpack("<h", data_pair(payloads, 0x18B00C, 2)[0])[0]
    alternate = unpack("<h", data_pair(payloads, 0x18AFD4, 2)[0])[0]
    source = next(raw for raw in range(1, 256) if (raw * 15 >> 1) - 480 >= threshold)
    inputs = [(raw * 15 >> 1) - 480 for raw in (source - 1, source)]
    high = [curve_value(curve, inputs[1]) for curve in decoded[0x18AFAE]]
    blend_byte = 128
    active_percent = (6400 - 25 * blend_byte) >> 6
    blended = [sat16(target + trunc_div(sat16(alternate - target) * active_percent, 100))
               for target in high]
    return dict(
        status="verified-for-traced-selector-path",
        compared_stocks=list(payloads),
        matching_storage_windows=equal_windows,
        differing_object=dict(start=hx(curve_start), end_exclusive=hx(curve_end),
                              changed_bytes=sum(a != b for a, b in zip(curves["260a"], curves["4911"])),
                              base_sha256=sha256(curves["260a"]), csl_sha256=sha256(curves["4911"])),
        raw4_request=dict(signed_input_threshold=threshold, threshold_address="0x8018B00C",
                          alternate_gate="D000C68D.bit4", requires_winning_priority=True,
                          requires_active_equals_pending_for_non_reset=True,
                          source_byte="C0003CF0", adjacent_source_values=[source - 1, source],
                          adjacent_scaled_inputs=inputs),
        bounded_publication=dict(raw_curve_input=inputs[1], initial_active_raw=1,
                                 pending_raw=4, supplied_mid_blend_byte=blend_byte,
                                 blended_base_csl=blended, committed_base_csl=high),
        boundary="Supplied upstream states, not live request frequency, downstream safety or release approval.",
    )


def scenarios(payloads, decoded):
    def value(offset, index, *inputs):
        return decoded[offset][index][2][inputs]

    def scalar(offset, fmt):
        return [unpack(fmt, raw)[0] for raw in data_pair(payloads, offset, 1 if fmt == "<B" else 2)]

    result = []

    def add(group, check, inputs, values):
        result.append(dict(group=group, check=check, supplied_raw_inputs=inputs, outputs=values))

    torque = "torque-request-and-load"
    for bit, offset in ((1, 0x1A7BEE), (0, 0x1A7D02)):
        branches = decoded[offset]
        axes = [axis[0] for axis in branches[0][:2]]
        if any(branch[3] is None or any(knot not in axis for knot, axis in zip(axes, branch[:2]))
               for branch in branches):
            raise ValueError("Expected uniform torque-limit tables sharing the supplied knot")
        add(torque, "selected uniform torque-limit lookup before filter",
            {"selector_bit": bit, "axes": axes}, [branch[3] for branch in branches])
    selector = scalar(0x197067, "<B")
    if selector != [1, 0] or scalar(0x197060, "<B") != [0, 0]:
        raise ValueError("Stock load selector path changed")
    cap = [scalar(0x183E72, "<h")[0], 18000]
    add(torque, "signed maximum then minimum; fallback held at 18000",
        {"d11": 20000, "other_maximum_operand": 17000, "fallback": 18000},
        [min(max(20000, 17000), c) for c in cap])
    boost = "boost-offset-and-regulator"
    if scalar(0x1A2311, "<B") != [0, 0] or scalar(0x1A2310, "<B") != [0, 1]:
        raise ValueError("Stock boost correction switches changed")
    add(boost, "offset-adjusted ratio at nonzero denominator",
        {"unscaled": 1000, "channel_denominator": 32768},
        [1000, min(65535, max(1000, (1000 << 16) // 32768))])
    add(boost, "compressor lookup at common high-flow knot",
        {"first_axis": 8274, "second_axis": 51008},
        [value(0x1AFA84, i, 8274, 51008) for i in range(2)])
    ignition = "ignition-and-protection"
    if scalar(0x1B2F7C, "<B") != [0, 0]:
        raise ValueError("Expected the stock ignition offset gate to be clear")
    add(ignition, "protection lookup stored before cleared offset gate",
        {"enclosing_condition": 1, "first_axis": 500, "second_axis": 17000, "gate": 0},
        [value(0x1B3E76, i, 500, 17000) for i in range(2)])
    start = "startup-fuel-catalyst-and-obd"
    if (scalar(0x1A22A8, "<B") != [0x18, 0x18] or scalar(0x1A22A1, "<B") != [5, 5]
            or scalar(0x18834C, "<H") != [0, 0]):
        raise ValueError("Stock start lookup, multiplier or addition changed")
    add(start, "start map times multiplier, shifted and saturated",
        {"map_axes": [900, 9000], "multiplier_axis": 4800, "lookup_guards": "selected"},
        [min(65535, (value(0x1A1A80, i, 900, 9000) * value(0x188324, i, 4800)) >> 15)
         for i in range(2)])
    limits = zip(scalar(0x1849D4, "<h"), scalar(0x1849D6, "<h"), strict=True)
    add(start, "catalyst-labeled signed clamp and saturating addition",
        {"incoming_step": 150, "previous_value": 1000, "lookup_guards": "clamp path"},
        [sat16(1000 + max(lo, min(150, hi))) for hi, lo in limits])
    return result


def review(packages):
    payloads = stock(packages)
    program, spans, record = package_record(
        packages, "1a84", "029_040_001", ("program", "descriptor", "program", "descriptor"))
    for address, expected in ANCHORS.items():
        raw = bytes.fromhex(expected)
        if read_mapped(program, spans, address, len(raw)) != raw:
            raise ValueError(f"{hx(address)}: instruction evidence differs from stock")
    groups, decoded = {}, {}
    for name, (decision, tables, fields, reason) in GROUPS.items():
        groups[name] = dict(decision=decision, reason=reason, tables=[], context=[])
        for spec in tables:
            row, data = table(payloads, spec)
            groups[name]["tables"].append(row)
            decoded[spec[0]] = data
        for offset, length in fields:
            pairs = data_pair(payloads, offset, length)
            groups[name]["context"].append(dict(storage_row(offset, pairs), raw_hex=[p.hex() for p in pairs]))
    groups["torque-request-and-load"]["mixed_request_objects"] = list(mixed_rows(payloads))
    groups["cooling-target-and-selection"]["offline_closure"] = cooling_paths(payloads, decoded)
    groups["cooling-target-and-selection"]["selector_compatibility"] = (
        cooling_selector_compatibility(payloads, decoded))
    return {
        "inputs": [{"id": key, "version": "029.040.254", "market": "EU6",
                    "gearbox": ("HG" if key == "260a" else "DKG"),
                    "package_sha256": PINNED_PACKAGES[key]} for key in ("260a", "4911")],
        "common_program": record,
        "scope": "Named dependency groups and supplied-input fragments; not complete object coverage or live execution.",
        "verified_instruction_anchors": {hx(address): raw for address, raw in ANCHORS.items()},
        "transfer_allowlist": [],
        "default_disposition": "retain-260a; no transfer outside the explicit allowlist",
        "groups": groups,
        "supplied_input_witnesses": scenarios(payloads, decoded),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=ROOT / "bmw-ecu-archive/psdzdata/swe/swfl")
    parser.add_argument("--output", type=Path, default=EVIDENCE / "dependency-group-review.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(review(args.swfl), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
