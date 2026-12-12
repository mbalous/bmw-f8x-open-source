#!/usr/bin/env python3
"""Inventory the CSL donor and manual controls without producing a calibration."""

import argparse
import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.swfl.compare_s55_swfl import BASE, VERSION, package_layout


START, END, DESCRIPTOR, CAL_END = 0x80180000, 0x801FFC00, 0x801FFD00, 0x80200000
CAL_TARGETS = ((START, END), (DESCRIPTOR, CAL_END))
PROGRAM_TARGETS = ((0x80020000, 0x8017FC00), (0x8017FD00, START),
                   (0x80220000, 0x803FFC00), (0x803FFD00, 0x80400000))
IDS = ("260a", "260b", "260c", "260d", "38a8", "38aa", "38ac", "38ae",
       "38b0", "38b2", "4911", "4913", "4a33", "4a37", "4a3b")
IMAGES = {
    "260b": "510_S55_BG2_EU6_DKG_254.bin",
    "38aa": "510_S55_Comp_EU6_DKG_254.bin",
    "38b0": "510_S55_GTS_EU6_DKG_254.bin",
    "4911": "510_S55_CSL_EU6_DKG_254.bin",
}
XDF_HASH = "b613f6ab706d25887e0a39b8deb047b1a8343a0c0e9cd96f672cdf716eac3560"
REFERENCE_HASH = "54833b9029b46fdccb0985aef7d55166635510c63e00567f672db1fc80f99786"


PINNED_PACKAGES = {
    "1a84": "f077f4002d2f592042f7bd0c4107dd72ccbbf612d489b1df04fbaef40580ed73",
    "260a": "73bf0287b34265a63017c5c56812a54dc56e35c7bfbd6ca35b9936265d185e96",
    "260b": "da9bff31e85f54ff310f50c9c87c717e434f7615060d6ab019bedfa5381ea64c",
    "4911": "90a00986d2aacab30499e23eda8ef626fb2cefb0e4cb9d0951c4cfc9e2485aa7",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def pinned_file(path, digest):
    data = path.read_bytes()
    if sha256(data) != digest:
        raise ValueError(f"{path}: SHA-256 does not match the pinned research input")
    return data


def package_record(directory, identifier, version, roles):
    binary, root, layout = package_layout(directory, identifier, version)
    digest = sha256(binary)
    if identifier in PINNED_PACKAGES and PINNED_PACKAGES[identifier] != digest:
        raise ValueError(f"{identifier}: SHA-256 does not match the pinned research input")
    targets = PROGRAM_TARGETS if identifier == "1a84" else CAL_TARGETS
    if tuple(span[2:] for span in layout) != targets:
        raise ValueError(f"{identifier}: unexpected target segment layout")
    values = {}
    for node in root.findall(".//{*}DESC/{*}p/{*}br"):
        key, separator, value = (node.text or "").partition(":")
        if separator:
            values[key.strip()] = value.strip()
    variant = values.get("$DIF_VARIANTE", "").rstrip("_-")
    match = re.search(r"-(HG|DKG)-([A-Z0-9]+)$", variant)
    if identifier != "1a84" and (match is None or values.get("$DIF_Ref1") != "swfl-00001a84-029.040.001"):
        raise ValueError(f"{identifier}: unexpected variant or program dependency")
    stem = f"swfl_0000{identifier}"
    return binary, layout, {
        "identifier": f"0000{identifier}", "version": version.replace("_", "."),
        "variant": variant or None, "gearbox": match[1] if match else None,
        "market": match[2] if match else None,
        "developer_comment": values.get("$DIF_Entwickler_Kommentar"),
        "dependency": values.get("$DIF_Ref1"),
        "signature_status": root.findtext(".//{*}SD[@SI='SignatureStatus']"),
        "binary_file": f"{stem}.bin.{version}",
        "xml_file": f"{stem}.xml.{version}",
        "binary_sha256": digest,
        "xml_sha256": sha256((directory / f"{stem}.xml.{version}").read_bytes()),
        "segments": [
            {"role": role, "source_start": first, "source_end_exclusive": last,
             "target_start": target, "target_end_exclusive": end}
            for role, (first, last, target, end) in zip(roles, layout)
        ],
    }


def verify_image(label, image, binary, layout):
    for first, last, target, end in layout:
        if target < BASE or image[target - BASE:end - BASE] != binary[first:last]:
            raise ValueError(f"{label}: mismatch in mapped segment at {target:#x}")


def xdf_objects(data):
    root = ET.fromstring(data)
    header = root.find("XDFHEADER")
    offset = header.find("BASEOFFSET") if header is not None else None
    if offset is None or int(offset.get("offset", "1"), 0):
        raise ValueError("XDF must have a zero base offset")
    objects, excluded = {}, []
    for index, item in enumerate(root):
        if item.tag == "XDFHEADER":
            continue
        parts = item.findall("XDFAXIS") if item.tag == "XDFTABLE" else [item]
        for part in parts:
            name = f"{index}:{part.get('id', item.tag)}"
            entry = {"title": item.findtext("title"), "xdf_id": item.get("uniqueid"),
                     "description": item.findtext("description"),
                     "kind": item.tag, "axis": part.get("id"), "math": part.find("MATH").get("equation")
                     if part.find("MATH") is not None else None}
            embedded = part.find("EMBEDDEDDATA")
            attrs = embedded.attrib if embedded is not None else {}
            entry["storage_attributes"] = attrs
            if "mmedaddress" not in attrs:
                excluded.append((name, "no-direct-storage", entry))
                continue
            bits = int(attrs.get("mmedelementsizebits", "0"), 0)
            rows = int(attrs.get("mmedrowcount", "1"), 0)
            cols = int(attrs.get("mmedcolcount", "1"), 0)
            index_count = part.findtext("indexcount")
            if item.tag not in ("XDFTABLE", "XDFCONSTANT"):
                entry["mask"] = item.findtext("mask")
                excluded.append((name, "item-kind-not-counted", entry))
            elif (bits not in (8, 16, 32) or min(rows, cols) < 1
                  or any(int(attrs.get(f"mmed{dimension}stridebits", "0"), 0)
                         for dimension in ("major", "minor"))
                  or (index_count is not None and part.get("id") in ("x", "y")
                      and int(index_count) != rows * cols)):
                excluded.append((name, "unsupported-layout", entry))
            else:
                start = BASE + int(attrs["mmedaddress"], 0)
                end = start + bits // 8 * rows * cols
                if not START <= start < end <= END:
                    excluded.append((name, "outside-calibration-payload", entry))
                else:
                    objects[name] = dict(entry, start=start, end_exclusive=end)
    extents = defaultdict(list)
    for name, entry in objects.items():
        extents[entry["start"], entry["end_exclusive"]].append(name)
    return objects, excluded, [names for names in extents.values() if len(names) > 1]


def holdout_result(manual, dkg, manual_us, dkg_us, comp_dkg, comp_manual):
    # Prediction sees only the two Base pairs and the EU Competition DKG byte.
    if manual != dkg and (manual, dkg) == (manual_us, dkg_us) and comp_dkg == dkg:
        return "correct-transfer" if manual == comp_manual else "wrong-transfer"
    if manual != dkg:
        return "abstained-changed" if comp_manual != comp_dkg else "abstained-unchanged"
    return "same" if comp_manual == comp_dkg else "missed-change"


def evidence_rows(payloads, objects, start=START, end=END):
    enter, leave = defaultdict(set), defaultdict(set)
    for name, entry in objects.items():
        enter[entry["start"]].add(name)
        leave[entry["end_exclusive"]].add(name)
    active = set()
    membership = ()
    for offset, (manual, dkg, csl, manual_us, dkg_us, csl_us, comp_manual, comp_dkg,
                 comp_manual_us, comp_dkg_us) in enumerate(zip(
                     *(payloads[i] for i in ("260a", "260b", "4911", "260c", "260d", "4913",
                                             "38a8", "38aa", "38ac", "38ae")), strict=True)):
        address = start + offset
        if address >= end:
            raise ValueError("payload extends beyond evidence range")
        if address in enter or address in leave:
            active.difference_update(leave.get(address, ()))
            active.update(enter.get(address, ()))
            membership = tuple(sorted(active))
        if manual == dkg:
            pattern = "same" if csl == dkg else "csl-only"
        elif csl == dkg:
            pattern = "csl-matches-base-dkg"
        elif csl == manual:
            pattern = "csl-matches-base-hg"
        else:
            pattern = "all-different"
        pair = (dkg, manual)
        eu_repeats = manual != dkg and pair == (comp_dkg, comp_manual)
        all_repeats = eu_repeats and pair == (dkg_us, manual_us) == (comp_dkg_us, comp_manual_us)
        csl_us_repeats = csl != dkg and (dkg, csl) == (dkg_us, csl_us)
        yield (pattern, eu_repeats, all_repeats, csl_us_repeats,
               holdout_result(manual, dkg, manual_us, dkg_us, comp_dkg, comp_manual), membership)


def write_ledger(path, payloads, objects, start=START, end=END):
    if any(len(payload) != end - start for payload in payloads.values()):
        raise ValueError("payload length does not match the ledger range")
    coverage, holdout = Counter(), Counter()
    per_span, per_item = defaultdict(Counter), defaultdict(Counter)
    address = start
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("target_start", "target_end_exclusive", "full_image_offset",
                         "pattern", "eu_comp_exact_dkg_to_hg", "four_pairs_exact_dkg_to_hg",
                         "us_exact_dkg_to_csl", "holdout", "xdf_storage_candidates", "disposition"))
        for evidence, group in groupby(evidence_rows(payloads, objects, start, end)):
            count = sum(1 for _ in group)
            pattern, eu, all_pairs, us, score, membership = evidence
            coverage[(pattern, bool(membership))] += count
            holdout[score] += count
            for name in membership:
                per_span[name][score] += count
            for item in {name.split(":", 1)[0] for name in membership}:
                per_item[item][score] += count
            writer.writerow((f"0x{address:08X}", f"0x{address + count:08X}", f"0x{address - BASE:06X}",
                             pattern, eu, all_pairs, us, score, " ".join(membership),
                             "unreviewed-context" if pattern == "same" else "unresolved"))
            address += count
    if address != end:
        raise ValueError("ledger does not cover the expected range")
    return {f"{pattern}:{'xdf' if covered else 'no-xdf'}": count
            for (pattern, covered), count in coverage.items()}, holdout, per_span, per_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--xdf", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    program, program_layout, record = package_record(
        args.packages, "1a84", "029_040_001", ("program", "descriptor", "program", "descriptor"))
    reference = pinned_file(args.reference, REFERENCE_HASH)
    verify_image(args.reference.name, reference, program, program_layout)
    xdf = pinned_file(args.xdf, XDF_HASH)
    objects, excluded, shared_extents = xdf_objects(xdf)
    inventory, payloads, images = {"1a84": record}, {}, {}
    for identifier in IDS:
        binary, layout, inventory[identifier] = package_record(
            args.packages, identifier, VERSION, ("calibration", "descriptor"))
        first, last, _, _ = layout[0]
        payloads[identifier] = binary[first:last]
        if identifier in IMAGES:
            path = args.images / IMAGES[identifier]
            image = path.read_bytes()
            if len(image) != len(reference):
                raise ValueError(f"{path.name}: unexpected full-image size")
            verify_image(path.name, image, program, program_layout)
            verify_image(path.name, image, binary, layout)
            images[path.name] = sha256(image)
    if not args.output_dir.is_dir():
        raise ValueError(f"{args.output_dir}: output directory does not exist")
    coverage, holdout, by_span, by_item = write_ledger(args.output_dir / "payload-ledger.csv", payloads, objects)
    intervals = sorted((*CAL_TARGETS, *(span[2:] for span in program_layout)))
    gaps = [(left[1], right[0]) for left, right in
            zip([(BASE, BASE), *intervals], [*intervals, (BASE + len(reference),) * 2])
            if left[1] < right[0]]
    report = {
        "packages": inventory, "mapped_full_images_sha256": images,
        "reference_sha256": REFERENCE_HASH, "xdf_sha256": XDF_HASH,
        "unmapped_target_ranges_end_exclusive": gaps,
        "xdf_candidates": objects, "xdf_excluded": excluded, "xdf_shared_extents": shared_extents,
        "coverage": coverage, "holdout": holdout, "holdout_by_xdf_candidate": by_span,
        "holdout_by_xdf_item_known_storage": by_item,
    }
    (args.output_dir / "evidence.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"coverage": coverage, "holdout": holdout}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
