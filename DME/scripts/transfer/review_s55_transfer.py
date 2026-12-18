#!/usr/bin/env python3
"""Account for the complete S55 payload and report blocked transfers, never bytes."""

import argparse
import csv
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from bisect import bisect_right
from collections import Counter
from itertools import groupby
from pathlib import Path
from struct import unpack

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.transfer.audit_s55_manual_csl import (
    END, IDS, IMAGES, START, XDF_HASH, package_record, sha256, verify_image,
    write_ledger, xdf_objects,
)
from scripts.swfl.compare_s55_swfl import VERSION
from scripts.priority.replay_s55_priority_tables import ROLES, TABLES, read_mapped
from scripts.swfl.validate_s55_tail_fields import validate_main


ROOT = Path(__file__).resolve().parents[2]
XDF = ROOT / "BMW-XDFs/F series N55 S55 N13/00001A841D2801.xdf"
EVIDENCE = ROOT / "research/differences/s55-manual-csl-evidence/transfer"
RESEARCH_XDF_HASH = "b883974cc6394963ac90daf1c48bfaa79a785848da72d3852812ae5cfeb5862a"
EXTERNAL_GATES = (
    "live RAM, overlays and scheduling are not captured",
    "physical signal definitions and hardware margins are not established",
    "EU6 compliance and measured behavior cannot be certified statically",
    "descriptor/signature acceptance and authorized programming are not established",
)
RESIDUAL_LAYOUTS = (
    (0x801A73C8, 6, 0, "h", "h", "signed six-knot control-reference curve"),
    (0x801AC364, 10, 12, "H", "H", "conditional request table; second axis signed16"),
    (0x801ACA8C, 6, 0, "H", "h", "unsigned-axis signed control bound curve"),
    (0x801ACAA6, 6, 0, "H", "h", "unsigned-axis signed companion bound curve"),
)
FACTORIAL_IDS = ("260a", "38a8", "260b", "38aa", "4911")


def traced_objects():
    objects = {}
    for bit, addresses in TABLES.items():
        for role, address in zip(ROLES, addresses):
            objects[f"trace:{address:08x}"] = dict(
                start=address, end_exclusive=address + 144,
                title=f"priority {role}, selector bit4={int(bit)}",
                evidence="S55_manual_CS_gap_analysis.md#priority-control-path",
                boundary="code-backed storage; physical identity and transfer unresolved",
                raw_layout="6 signed16 knots;10 unsigned8 knots;60 signed16 cells",
                consumers="802CB9DE via signed lookup802870F2",
                dependencies="selector-bit4;enable-latch;coding;index;state;companions;limits;monitor",
            )
    for address, size, title in (
        (0x801A73C8, 26, "signed six-knot control-reference curve"),
        (0x801AC364, 286, "10x12 request companion, conditional lookup and inverse use"),
        (0x801ACA8C, 26, "six-knot signed control bound, unsigned axis"),
        (0x801ACAA6, 26, "companion six-knot signed control bound, unsigned axis"),
        (0x801D2C8A, 30, "embedded XML developer-label text and null padding"),
    ):
        objects[f"trace:{address:08x}"] = dict(
            start=address, end_exclusive=address + size, title=title,
            evidence="S55_manual_CS_gap_analysis.md#residual-conflicts",
            boundary="storage/code or identity evidence; transfer and physical effect unresolved",
        )
    for address, consumers, dependencies in (
        (0x801A73C8, "802CD22E/236 via signed curve802884B4",
         "changed-axis;source[a0-1BC8];selector[a0-1EF].bit6;alternate-candidates;priority"),
        (0x801AC364, "802D6B56 and802D7C02;lookup80287572;inverse80287A0A",
         "configuration-pointer;request-sign;companion-tables;inverse-monotonicity;physical-output"),
        (0x801ACA8C, "802D7650 via80288840;stores[a0-152E]",
         "unsigned-source;changed-axis;paired-curve801ACAA6;blend-gates;output[a0-1532]"),
        (0x801ACAA6, "802D7638 via80288840;stores[a0-1530]",
         "unsigned-source;changed-axis;paired-curve801ACA8C;blend-gates;output[a0-1532]"),
        (0x801D2C8A, "default-directory8015464C;XML developer-comment suffix",
         "identity-and-format;no-functional-use-exemption"),
    ):
        objects[f"trace:{address:08x}"].update(consumers=consumers, dependencies=dependencies)
    objects["trace:801d2c8a"]["raw_layout"] = "30 bytes of developer-label text and null padding"
    for address in (0x801FFB78, 0x801FFBFC):
        objects[f"integrity:{address:08x}"] = dict(
            start=address, end_exclusive=address + 4, title="stock integrity field",
            evidence="S55_manual_CS_gap_analysis.md#tail-integrity",
            boundary="stock calculation reproduced; runtime verifier unresolved",
            raw_layout="little-endian32 stock derived field",
            consumers="bulk-copy/range check only;field-specific verifier unresolved",
            dependencies="entire-payload;tail-residues;descriptor;authorized-packaging",
        )
    return objects


def review_ranges(rows):
    previous = START
    for row in rows:
        start, end = (int(row[key], 16) for key in ("target_start", "target_end_exclusive"))
        if start != previous or not start < end <= END:
            raise ValueError("Range ledger has a gap, overlap or invalid boundary")
        previous = end
        pattern = row["pattern"]
        if pattern not in ("same", "csl-only", "csl-matches-base-dkg",
                           "csl-matches-base-hg", "all-different"):
            raise ValueError(f"Unknown comparison pattern: {pattern}")
        different = pattern not in ("same", "csl-matches-base-hg")
        integrity = any(key.startswith("integrity:")
                        for key in row["xdf_storage_candidates"].split())
        manual_preservation = pattern in ("csl-matches-base-dkg", "all-different")
        yield dict(
            row, byte_count=end - start,
            manual_vs_csl_different=different,
            disposition=("integrity-no-transfer" if integrity else
                         "preserve-260a" if different else "equal-no-transfer"),
            decision_status=("derived-field-not-donor" if integrity else
                             "manual-preservation-required" if manual_preservation else
                             "CSL-transfer-blocked" if different else "no-transfer"),
            semantic_status=("unresolved" if different else "context-not-approved"),
            reason=("stock integrity values are derived, not donor constants" if integrity else
                    "retain 260a under the manual/transmission preservation policy; "
                    "field-level interpretation is separate" if manual_preservation else
                    "no object-level manual/EU6 preservation proof" if different else
                    "stored equality does not prove equal execution or compatible dependencies"),
        )
    if previous != END:
        raise ValueError("Range ledger does not cover the complete payload")


def validate_proposals(proposals, objects):
    """Reject unsupported transfer specs; no proposals are implicitly approved."""
    seen = []
    for proposal in proposals:
        key = proposal.get("object")
        if key not in objects:
            raise ValueError(f"Unknown transfer object: {key}")
        obj = objects[key]
        if proposal.get("start") != obj["start"] or proposal.get("end_exclusive") != obj["end_exclusive"]:
            raise ValueError(f"{key}: partial object or inconsistent bounds")
        if any(obj["start"] < end and start < obj["end_exclusive"] for start, end in seen):
            raise ValueError(f"{key}: overlapping proposals")
        seen.append((obj["start"], obj["end_exclusive"]))
        if proposal.get("source") != "4911" or proposal.get("baseline") != "260a":
            raise ValueError(f"{key}: expected exact manual baseline and CSL source")
        if obj.get("transfer_supported") is not True:
            raise ValueError(f"{key}: manual/EU6 dependency proof is unresolved")


def calibration_signature(base_hg, comp_hg, base_dkg, comp_dkg, csl):
    base_contrast, comp_contrast = base_hg != base_dkg, comp_hg != comp_dkg
    if not base_contrast and not comp_contrast:
        transmission = "no-gearbox-contrast"
    elif (base_hg, base_dkg) == (comp_hg, comp_dkg):
        transmission = "repeated-gearbox-values"
    elif base_contrast and comp_contrast:
        transmission = "both-pairs-variant-dependent"
    else:
        transmission = ("base-only-gearbox-contrast" if base_contrast
                        else "competition-only-gearbox-contrast")
    if csl == base_dkg == comp_dkg:
        relation = "same-as-both-DKG"
    elif csl == comp_dkg:
        relation = "competition-shared"
    elif csl == base_dkg:
        relation = "base-shared"
    else:
        relation = "distinct-from-both-DKG"
    return transmission, relation, base_hg != csl


def factorial_rows(payloads, ranges, start=START, end=END):
    if any(identifier not in payloads or len(payloads[identifier]) != end - start
           for identifier in FACTORIAL_IDS):
        raise ValueError("Five-way controls are missing or do not cover the expected range")
    previous = start
    for span in ranges:
        first, last = (int(span[key], 16) for key in ("target_start", "target_end_exclusive"))
        if first != previous or not first < last <= end:
            raise ValueError("Five-way source ranges have a gap, overlap or invalid boundary")
        previous = first

        def signatures():
            for address in range(first, last):
                values = (payloads[identifier][address - start] for identifier in FACTORIAL_IDS)
                scope = ("integrity" if any(field <= address < field + 4
                                           for field in (0x801FFB78, 0x801FFBFC)) else
                         "identity" if 0x801D2C8A <= address < 0x801D2CA8 else "calibration-payload")
                yield scope, *calibration_signature(*values)

        for signature, group in groupby(signatures()):
            count = sum(1 for _ in group)
            scope, transmission, relation, different = signature
            masked = transmission != "no-gearbox-contrast"
            action = ("exclude-known-metadata" if scope != "calibration-payload" else
                      "preserve-260a-transmission" if masked else
                      "already-matches-CSL" if not different else
                      "competition-shared-candidate" if relation == "competition-shared" else
                      "CSL-specific-candidate")
            yield dict(
                target_start=f"0x{previous:08X}", target_end_exclusive=f"0x{previous + count:08X}",
                full_image_offset=f"0x{previous - 0x80000000:06X}", byte_count=count,
                scope=scope, transmission_evidence=transmission, gearbox_mask=masked,
                csl_dkg_relation=relation, manual_vs_csl_different=different, mapping_action=action,
                outside_registered_storage=not span["xdf_storage_candidates"],
                storage_candidates=span["xdf_storage_candidates"],
                **{f"start_byte_{identifier}": f"0x{payloads[identifier][previous - start]:02X}"
                   for identifier in FACTORIAL_IDS},
            )
            previous += count
    if previous != end:
        raise ValueError("Five-way source ranges do not cover the expected range")


def factorial_object_rows(storage, mapping):
    parts = [(int(row["target_start"], 16), int(row["target_end_exclusive"], 16),
              row["mapping_action"]) for row in mapping]
    ends = [last for _, last, _ in parts]
    for obj in storage:
        first, last = (int(obj[key], 16) for key in ("target_start", "target_end_exclusive"))
        counts = Counter()
        for index in range(bisect_right(ends, first), len(parts)):
            left, right, action = parts[index]
            if left >= last:
                break
            counts[action] += min(last, right) - max(first, left)
        if sum(counts.values()) != last - first:
            raise ValueError(f"{obj['object']}: five-way map does not cover the storage span")
        masked = counts["preserve-260a-transmission"]
        competition, csl = (counts[action] for action in
                            ("competition-shared-candidate", "CSL-specific-candidate"))
        yield dict(
            object=obj["object"], target_start=obj["target_start"],
            target_end_exclusive=obj["target_end_exclusive"], title=obj["title"],
            transmission_preservation_bytes=masked, competition_shared_candidate_bytes=competition,
            csl_specific_candidate_bytes=csl, excluded_metadata_bytes=counts["exclude-known-metadata"],
            mixed_transmission_and_candidate=bool(masked and (competition or csl)),
            interpretation="storage context only; compare full axes/cells before proposing a transfer",
        )


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"{path}: refusing an empty evidence report")
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def residual_storage(payloads):
    for address, nx, ny, axis_type, cell_type, role in RESIDUAL_LAYOUTS:
        cells = nx * ny if ny else nx
        size = 2 + 2 * (nx + ny + cells)
        for identifier, payload in payloads.items():
            raw = payload[address - START:address - START + size]
            if len(raw) != size or raw[0] != nx or (ny and raw[1] != ny):
                raise ValueError(f"{identifier}: residual object dimensions changed at {address:08X}")
            axis1 = unpack(f"<{nx}{axis_type}", raw[2:2 + nx * 2])
            axis2 = unpack(f"<{ny}h", raw[2 + nx * 2:2 + (nx + ny) * 2])
            values = unpack(f"<{cells}{cell_type}", raw[2 + (nx + ny) * 2:])
            yield dict(
                package=identifier, target_start=f"0x{address:08X}",
                target_end_exclusive=f"0x{address + size:08X}", role=role,
                axis1_type=axis_type, axis1_raw=";".join(map(str, axis1)),
                axis2_type="h" if ny else "", axis2_raw=";".join(map(str, axis2)),
                cell_type=cell_type, cells_raw=";".join(map(str, values)),
                sha256=sha256(raw), disposition="preserve-260a; semantics/dependencies unresolved",
            )


def manual_donor_decisions(payloads, mapping, program, spans):
    for address, expected in (
        (0x802D2A08, "d944c8caae25"),
        (0x802D2A1C, "6dfd8ba1d902aa4eb4c2"),
        (0x80286D36, "1444025909484108"),
        (0x80287C60, "09f2c008"),
        (0x80072DB4, "9993304008000c32"),
        (0x8015430C, "a0b61ba0a8b61b80"),
    ):
        expected_bytes = bytes.fromhex(expected)
        if read_mapped(program, spans, address, len(expected_bytes)) != expected_bytes:
            raise ValueError(f"{address:#x}: manual donor reader evidence changed")
    base, comp = (payloads[key] for key in ("260a", "38a8"))
    disagreements = {
        address
        for row in mapping if row["scope"] == "calibration-payload" and row["gearbox_mask"]
        for address in range(int(row["target_start"], 16), int(row["target_end_exclusive"], 16))
        if base[address - START] != comp[address - START]
    }
    decisions = []
    for start, end, disputed_start, disputed_end, role in (
        (0x801AAF08, 0x801AAF3A, 0x801AAF34, 0x801AAF39, "comfort ramp map"),
        (0x801BB6A0, 0x801BB6A8, 0x801BB6A4, 0x801BB6A6, "counter bytes and stock subrange integrity word"),
    ):
        disputed = set(range(disputed_start, disputed_end))
        if disagreements.intersection(range(start, end)) != disputed:
            raise ValueError(f"{start:#x}: manual donor disagreement coverage changed")
        disagreements -= disputed
        stock = {key: payloads[key][start - START:end - START] for key in FACTORIAL_IDS}
        decision = dict(role=role, source="260a", start=f"0x{start:08X}", end_exclusive=f"0x{end:08X}",
                        disputed_start=f"0x{disputed_start:08X}", disputed_end_exclusive=f"0x{disputed_end:08X}",
                        selected_disputed_hex=base[disputed_start - START:disputed_end - START].hex(),
                        stock_object_hex={key: raw.hex() for key, raw in stock.items()})
        if start == 0x801AAF08:
            if any(raw[:2] != b"\x04\x04" for raw in stock.values()):
                raise ValueError("Expected a 4x4 comfort ramp map")
            decision["upper_endpoint_raw"] = {key: unpack("<H", raw[-2:])[0] for key, raw in stock.items()}
            decision["reason"] = "Preserve the Base Manual ramp axes and cells as a unit."
        else:
            decision["reason"] = ("Preserve the counter bytes and all four stock additive-complement bytes; "
                                  "the field-specific runtime reader is unverified.")
        decisions.append(decision)
    if disagreements:
        raise ValueError(f"Unaccounted manual donor disagreements: {sorted(map(hex, disagreements))}")
    return decisions


def create_review(packages, images, xdf):
    xdf_data = xdf.read_bytes()
    if sha256(xdf_data) != RESEARCH_XDF_HASH:
        raise ValueError("Research XDF hash changed; review its provenance before updating the pin")
    candidates, excluded, aliases = xdf_objects(xdf_data)
    objects = {
        f"xdf:{key}": dict(value, boundary="unverified XDF storage span, not a complete object",
                          evidence="current research XDF")
        for key, value in candidates.items()
    }
    objects.update(traced_objects())
    program, program_spans, program_record = package_record(
        packages, "1a84", "029_040_001", ("program", "descriptor", "program", "descriptor"))
    payloads, inventory, image_hashes = {}, {"1a84": program_record}, {}
    descriptors = []
    identities = []
    for identifier in IDS:
        binary, spans, inventory[identifier] = package_record(
            packages, identifier, VERSION, ("calibration", "descriptor"))
        first, last, _, _ = spans[0]
        payloads[identifier] = binary[first:last]
        label = payloads[identifier][0x52C8A:0x52CA8].split(b"\0", 1)[0].decode("ascii")
        if label != inventory[identifier]["developer_comment"].partition("#")[2]:
            raise ValueError(f"{identifier}: embedded label differs from XML developer-comment suffix")
        identities.append(dict(
            package=identifier, label_start="0x801D2C8A", label=label,
            byte_801d2ca1=f"0x{payloads[identifier][0x52CA1]:02X}",
            interpretation="byte belongs to the XML-matching developer-label string/padding",
        ))
        tail = validate_main(payloads[identifier])
        if not (tail["first_match"] and tail["final_match"] and tail["extended_crc_match"]):
            raise ValueError(f"{identifier}: stock tail field verification failed")
        first, last, target, end = spans[1]
        descriptors.append(dict(package=identifier, target_start=f"0x{target:08X}",
                                target_end_exclusive=f"0x{end:08X}",
                                sha256=sha256(binary[first:last]),
                                disposition="excluded-signed-descriptor"))
        if identifier in IMAGES:
            image = (images / IMAGES[identifier]).read_bytes()
            if len(image) != 0x400000:
                raise ValueError(f"{identifier}: unexpected full-image size")
            verify_image(identifier, image, program, program_spans)
            verify_image(identifier, image, binary, spans)
            image_hashes[IMAGES[identifier]] = sha256(image)
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "ranges.csv"
        coverage, holdout, _, _ = write_ledger(path, payloads, objects)
        with path.open(newline="") as stream:
            ranges = list(review_ranges(csv.DictReader(stream)))
    storage = []
    for key, obj in sorted(objects.items(), key=lambda item: (item[1]["start"], item[0])):
        start, end = obj["start"], obj["end_exclusive"]
        manual, csl = (payloads[identifier][start - START:end - START]
                       for identifier in ("260a", "4911"))
        changed = sum(a != b for a, b in zip(manual, csl, strict=True))
        storage.append(dict(
            object=key, target_start=f"0x{start:08X}", target_end_exclusive=f"0x{end:08X}",
            title=obj["title"], boundary=obj["boundary"], evidence=obj["evidence"],
            raw_layout=obj.get("raw_layout", "see residual-storage report" if key.startswith("trace:")
                               else "XDF storage candidate; complete-object bounds unverified"),
            consumers=obj.get("consumers", "not independently validated by this review"),
            dependencies=obj.get("dependencies",
                                 "axes;runtime-gates;upstream-inputs;downstream-effects;manual-EU6"),
            manual_sha256=sha256(manual), csl_sha256=sha256(csl),
            differing_bytes=changed,
            disposition="preserve-260a" if changed else "equal-no-transfer",
            transfer_supported=False,
        ))
    counts = Counter()
    outside_storage = Counter()
    for row in ranges:
        counts[row["pattern"]] += row["byte_count"]
        if row["manual_vs_csl_different"] and not row["xdf_storage_candidates"]:
            outside_storage[row["pattern"]] += row["byte_count"]
    mapping = list(factorial_rows(payloads, ranges))
    mapping_objects = list(factorial_object_rows(storage, mapping))
    mapping_counts, mapping_differences, mapping_outside = Counter(), Counter(), Counter()
    transmission_counts = Counter()
    for row in mapping:
        action, count = row["mapping_action"], row["byte_count"]
        mapping_counts[action] += count
        if row["scope"] == "calibration-payload":
            transmission_counts[row["transmission_evidence"]] += count
        if row["manual_vs_csl_different"]:
            mapping_differences[action] += count
            if row["outside_registered_storage"]:
                mapping_outside[action] += count
    summary = dict(
        baseline="0000260a-029.040.254/HG/EU6",
        reference="00004911-029.040.254/DKG/EU6",
        program="00001a84-029.040.001",
        packages=inventory, mapped_full_images_sha256=image_hashes,
        research_xdf_sha256=sha256(xdf_data), historical_audit_xdf_sha256=XDF_HASH,
        historical_xdf_available_in_tracked_revisions=False,
        coverage=coverage, byte_patterns=dict(sorted(counts.items())),
        payload_bytes=sum(counts.values()),
        manual_vs_csl_different=sum(row["byte_count"] for row in ranges
                                   if row["manual_vs_csl_different"]),
        outside_registered_storage_bytes=sum(outside_storage.values()),
        outside_registered_storage_by_pattern=dict(sorted(outside_storage.items())),
        ranges_without_registered_storage=sum(not row["xdf_storage_candidates"] for row in ranges),
        manual_preservation_policy="retain 260a manual/DKG differences; interpretation is separate",
        five_way_mapping=dict(
            controls=list(FACTORIAL_IDS),
            gearbox_mask="union of Base HG/DKG and Competition HG/DKG byte differences",
            transmission_evidence_bytes=dict(sorted(transmission_counts.items())),
            payload_bytes_by_action=dict(sorted(mapping_counts.items())),
            manual_vs_csl_differences_by_action=dict(sorted(mapping_differences.items())),
            outside_registered_storage_differences_by_action=dict(sorted(mapping_outside.items())),
            candidate_meaning="calibration comparison workset, not approved transfers or object boundaries",
            metadata_exclusions="two known four-byte integrity fields and 30-byte developer label",
            mixed_registered_storage_spans=sum(row["mixed_transmission_and_candidate"]
                                              for row in mapping_objects),
            manual_donor_decisions=manual_donor_decisions(payloads, mapping, program, program_spans),
        ),
        parsed_xdf_storage_candidates=len(candidates), excluded_xdf_items=len(excluded),
        shared_xdf_extent_groups=len(aliases), known_manual_byte_holdout=dict(holdout),
        proposed_transfers=[], proposed_changed_bytes=0,
        static_transfer_ready=False, vehicle_ready=False,
        blockers=list(EXTERNAL_GATES) + [
            "CSL-associated transfers lack complete object semantics and manual-preservation dependency proof",
            "independent state3 arithmetic slices pass, but complete state3 composition is unverified",
            "priority scheduling and physical-endpoint composition remains incomplete",
        ],
        excluded_ranges=[
            dict(start="0x801FFC00", end_exclusive="0x801FFD00", reason="XML hole"),
            dict(start="0x801FFD00", end_exclusive="0x80200000", reason="signed descriptor"),
        ],
    )
    validate_proposals(summary["proposed_transfers"], objects)
    return (ranges, storage, descriptors, identities, list(residual_storage(payloads)),
            mapping, mapping_objects, summary)


def write_review(packages, images, xdf, output):
    (ranges, storage, descriptors, identities, residuals,
     mapping, mapping_objects, summary) = create_review(packages, images, xdf)
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (("static-transfer-ranges.csv", ranges),
                       ("static-transfer-storage.csv", storage),
                       ("static-transfer-descriptors.csv", descriptors),
                       ("static-identity-labels.csv", identities),
                       ("static-residual-storage.csv", residuals),
                       ("calibration-five-way-map.csv", mapping),
                       ("calibration-five-way-storage.csv", mapping_objects)):
        write_csv(output / name, rows)
    (output / "static-transfer-review.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=ROOT / "bmw-ecu-archive/psdzdata/swe/swfl")
    parser.add_argument("--images", type=Path, default=ROOT / "bmw-ecu-archive/dme_bin")
    parser.add_argument("--xdf", type=Path, default=XDF)
    parser.add_argument("--output-dir", type=Path, default=EVIDENCE)
    parser.add_argument("--require-ready", action="store_true",
                        help="Return failure unless a supported static transfer specification exists")
    args = parser.parse_args()
    summary = write_review(args.swfl, args.images, args.xdf, args.output_dir)
    print(f"Accounted for {summary['payload_bytes']} payload bytes; "
          f"{summary['manual_vs_csl_different']} manual/CSL differences. "
          "NO-GO: no CSL transfers approved; preserve 260a. No binary produced.")
    print("Five-way calibration differences: " + json.dumps(
        summary["five_way_mapping"]["manual_vs_csl_differences_by_action"], sort_keys=True))
    if args.require_ready and not summary["static_transfer_ready"]:
        print("Static transfer readiness blocked: " + "; ".join(summary["blockers"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
