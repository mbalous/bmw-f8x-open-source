#!/usr/bin/env python3
"""Compare S55 SWFL segments without reconstructing or modifying an image."""

import argparse
import csv
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


IDS = ("260a", "260b", "4911", "38a8", "38aa")
MARKET_IDS = ("260c", "260d", "4913", "38ac", "38ae")
VERSION = "029_040_254"
BASE = 0x80000000


def package_layout(directory, identifier, version=VERSION):
    stem = f"swfl_0000{identifier}"
    binary = (directory / f"{stem}.bin.{version}").read_bytes()
    root = ET.parse(directory / f"{stem}.xml.{version}").getroot()
    ident = root.find(".//{*}SD[@SI='Identifier']")
    xml_version = root.find(".//{*}SD[@SI='Version']")
    if ident is None or ident.text != f"0000{identifier}" or xml_version is None or xml_version.text != version:
        raise ValueError(f"{stem}: XML identity or version mismatch")
    segments = []
    for segment in root.findall(".//{*}FLASH-SEGMENT"):
        if segment.get("COMPRESSION-STATUS") != "UNCOMPRESSED":
            raise ValueError(f"{stem}: compressed segment is unsupported")
        def number(name):
            node = segment.find(f"{{*}}{name}")
            if node is None or not node.text:
                raise ValueError(f"{stem}: missing {name}")
            return int(node.text, 16)
        first, last = number("SOURCE-START-ADDRESS"), number("SOURCE-END-ADDRESS")
        target, target_end = number("TARGET-START-ADDRESS"), number("TARGET-END-ADDRESS")
        if first < 0 or target < 0 or last < first or target_end - target != last - first or last >= len(binary):
            raise ValueError(f"{stem}: invalid segment bounds")
        segments.append((first, last + 1, target, target_end + 1))
    for column in (0, 2):
        ordered = sorted(segments, key=lambda span: span[column])
        if any(left[column + 1] > right[column] for left, right in zip(ordered, ordered[1:])):
            raise ValueError(f"{stem}: overlapping segments")
    if sum(last - first for first, last, _, _ in segments) != len(binary):
        raise ValueError(f"{stem}: segment coverage does not match binary size")
    return binary, root, sorted(segments, key=lambda span: span[2])


def load_package(directory, identifier, version=VERSION):
    binary, _, layout = package_layout(directory, identifier, version)
    return binary, {target + offset: value for first, last, target, _ in layout
                    for offset, value in enumerate(binary[first:last])}


def xdf_spans(path):
    spans = []
    root = ET.parse(path).getroot()
    for table in root.findall("XDFTABLE"):
        title = (table.findtext("title") or "").strip()
        description = " ".join((table.findtext("description") or "").split())
        for axis in table.findall("XDFAXIS"):
            data = axis.find("EMBEDDEDDATA")
            if data is None or "mmedaddress" not in data.attrib:
                continue
            attrs = data.attrib
            bits = int(attrs.get("mmedelementsizebits", "0"), 0)
            if bits not in (8, 16, 32):
                continue
            if int(attrs.get("mmedmajorstridebits", "0"), 0) or int(attrs.get("mmedminorstridebits", "0"), 0):
                continue
            size = bits // 8 * int(attrs.get("mmedrowcount", "1"), 0) * int(attrs.get("mmedcolcount", "1"), 0)
            start = BASE + int(attrs["mmedaddress"], 0)
            if size > 0:
                spans.append((start, start + size - 1, axis.get("id", "?"), title, description))
    return spans


def classification(bg2_hg_eu6, bg2_dkg_eu6, csl_dkg_eu6):
    if bg2_hg_eu6 == bg2_dkg_eu6 == csl_dkg_eu6:
        return "same"
    if bg2_hg_eu6 == bg2_dkg_eu6:
        return "BG2_HG_EU6=BG2_DKG_EU6!=CSL_DKG_EU6"
    if bg2_dkg_eu6 == csl_dkg_eu6:
        return "BG2_DKG_EU6=CSL_DKG_EU6!=BG2_HG_EU6"
    if bg2_hg_eu6 == csl_dkg_eu6:
        return "BG2_HG_EU6=CSL_DKG_EU6!=BG2_DKG_EU6"
    return "all-different"


def verify_radiff(path, maps):
    expected = {}
    pattern = re.compile(r"^(0x[0-9a-f]+) ([0-9a-f]+) => ([0-9a-f]+) (0x[0-9a-f]+)$", re.I)
    for line in path.read_text().splitlines():
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError(f"unrecognized radiff line: {line!r}")
        old_offset, old, new, new_offset = match.groups()
        if old_offset != new_offset or len(old) != len(new):
            raise ValueError(f"unexpected radiff shape: {line!r}")
        for i, (x, y) in enumerate(zip(bytes.fromhex(old), bytes.fromhex(new))):
            addr = BASE + int(old_offset, 16) + i
            if addr in expected or x == y:
                raise ValueError(f"duplicate or unchanged radiff byte at {addr:#x}")
            expected[addr] = (x, y)
    base_dkg, csl_dkg = maps["260b"], maps["4911"]
    actual = {addr: (base_dkg[addr], csl_dkg[addr]) for addr in base_dkg
              if base_dkg[addr] != csl_dkg[addr]}
    if expected != actual:
        missing, extra = expected.keys() - actual.keys(), actual.keys() - expected.keys()
        mismatched = sum(expected[k] != actual[k] for k in expected.keys() & actual.keys())
        raise ValueError(f"radiff mismatch: {len(missing)} missing, {len(extra)} extra, {mismatched} values")
    return len(actual)


def verify_reference(program, reference):
    mismatches = 0
    for address, value in program.items():
        offset = address - BASE
        if offset < 0 or offset >= len(reference):
            raise ValueError(f"reference does not cover target {address:#x}")
        mismatches += value != reference[offset]
    if mismatches:
        raise ValueError(f"program/reference mismatch: {mismatches} bytes")
    return len(program)


def compare_markets(vectors):
    if len({len(vector) for vector in vectors.values()}) != 1:
        raise ValueError("market payload lengths differ")
    counts = Counter()
    order = ("260a", "260b", "4911", "260c", "260d", "4913", "38a8", "38aa", "38ac", "38ae")
    for (base_hg_eu, base_dkg_eu, csl_dkg_eu, base_hg_us, base_dkg_us,
         csl_dkg_us, comp_hg_eu, comp_dkg_eu, comp_hg_us, comp_dkg_us) in zip(
             *(vectors[identifier] for identifier in order)):
        if base_hg_eu == base_dkg_eu != csl_dkg_eu:
            counts["eu_cs_associated"] += 1
            if base_dkg_eu == base_dkg_us and csl_dkg_eu == csl_dkg_us:
                counts["eu_cs_same_us_dkg_values"] += 1
            if base_dkg_us != csl_dkg_us:
                counts["eu_cs_us_dkg_also_differs"] += 1
        if base_dkg_eu == csl_dkg_eu != base_hg_eu:
            counts["eu_manual_associated"] += 1
            if base_hg_eu == comp_hg_eu and base_dkg_eu == comp_dkg_eu:
                counts["eu_manual_same_eu_competition_values"] += 1
            if base_hg_eu == base_hg_us and base_dkg_eu == base_dkg_us:
                counts["eu_manual_same_us_base_values"] += 1
            if (base_hg_eu == comp_hg_eu == base_hg_us == comp_hg_us
                    and base_dkg_eu == comp_dkg_eu == base_dkg_us == comp_dkg_us):
                counts["eu_manual_same_all_four_pairs"] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing SWFL bin and XML files")
    parser.add_argument("--xdf", type=Path, help="optional XDF for candidate overlap labels")
    parser.add_argument("--radiff", type=Path, help="verify 260b/4911 against legacy full-image radiff")
    parser.add_argument("--reference", type=Path, help="verify covered 1a84 program bytes against a full reference image")
    parser.add_argument("--cross-market", action="store_true", help="compare additional US Base, CS and Competition packages")
    parser.add_argument("--csv", type=Path, help="write changed byte runs with equality pattern and XDF overlaps")
    args = parser.parse_args()
    packages = {identifier: load_package(args.directory, identifier) for identifier in IDS}
    maps = {identifier: package[1] for identifier, package in packages.items()}
    if any(m.keys() != maps["260a"].keys() for m in maps.values()):
        raise ValueError("package target segment coverage differs")
    for identifier, (binary, _) in packages.items():
        print(f"{identifier} sha256 {hashlib.sha256(binary).hexdigest()}")
    if args.radiff:
        print(f"legacy radiff: {verify_radiff(args.radiff, maps)} bytes match exactly")
    if args.reference:
        program, program_map = load_package(args.directory, "1a84", "029_040_001")
        reference = args.reference.read_bytes()
        print(f"1a84 sha256 {hashlib.sha256(program).hexdigest()}")
        print(f"reference sha256 {hashlib.sha256(reference).hexdigest()}")
        print(f"program/reference: {verify_reference(program_map, reference)} covered bytes match exactly")
        del program, program_map, reference
    if args.cross_market:
        payload_addresses = sorted(addr for addr in maps["260a"] if 0x80180000 <= addr <= 0x801FFBFF)
        vectors = {i: bytes(maps[i][addr] for addr in payload_addresses) for i in IDS}
        for identifier in MARKET_IDS:
            binary, mapping = load_package(args.directory, identifier)
            if mapping.keys() != maps["260a"].keys():
                raise ValueError(f"{identifier}: target segment coverage differs")
            vectors[identifier] = bytes(mapping[addr] for addr in payload_addresses)
            print(f"{identifier} sha256 {hashlib.sha256(binary).hexdigest()}")
        del binary, mapping
        for name, count in sorted(compare_markets(vectors).items()):
            print(f"market {name}: {count}")
    spans = xdf_spans(args.xdf) if args.xdf else []
    if args.xdf:
        print(f"XDF sha256 {hashlib.sha256(args.xdf.read_bytes()).hexdigest()}; {len(spans)} supported contiguous axis/cell spans")
    counts = Counter()
    runs = []
    current = None
    for addr in sorted(maps["260a"]):
        pattern = classification(*(maps[i][addr] for i in ("260a", "260b", "4911")))
        if pattern == "same":
            continue
        region = "payload" if addr < 0x801FFC00 else "descriptor"
        counts[(region, pattern)] += 1
        competition = maps["38a8"][addr] == maps["38aa"][addr]
        signature = (region, pattern, competition)
        if current and current[1] + 1 == addr and current[2] == signature:
            current[1] = addr
        else:
            current = [addr, addr, signature]
            runs.append(current)
    for (region, pattern), count in sorted(counts.items()):
        print(f"{region:10} {pattern:36} {count}")
    print(f"changed runs: {len(runs)}")
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(("target_start", "target_end", "region", "equality", "competition_pair_equal", "xdf_candidates"))
            for start, end, (region, pattern, competition) in runs:
                candidates = sorted({f"{axis}: {title} ({description})" for lo, hi, axis, title, description in spans if lo <= end and hi >= start})
                writer.writerow((f"0x{start:08X}", f"0x{end:08X}", region, pattern, competition, " | ".join(candidates)))
        print(f"inventory: {args.csv}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
