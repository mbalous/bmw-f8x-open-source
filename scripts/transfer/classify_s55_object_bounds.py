#!/usr/bin/env python3
"""Reconcile mixed objects and the frozen five-way uncatalogued workset."""

import argparse
import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from struct import unpack_from

if __package__ in (None, ""):
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[2])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)

from scripts.transfer.audit_s55_manual_csl import END, PROGRAM_TARGETS, START, package_record, pinned_file, sha256
from scripts.swfl.compare_s55_swfl import VERSION
from scripts.priority.replay_s55_priority_tables import lookup, read_mapped
from scripts.transfer.review_s55_transfer import EVIDENCE, FACTORIAL_IDS, ROOT, calibration_signature


MAP_HASH = "d230be5ae62ea5e37eead6f21f84023be24c4c54f73d2a3e3cb4fb2e7d5dc6f1"
COMP, CSL = "competition-shared-candidate", "CSL-specific-candidate"
EXPECTED = {COMP: 104, CSL: 3049}
CSL_IMAGE_HASH = "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89"
DIRECT_LOAD = re.compile(r"ld\.(b|bu|h|hu|w)\s+d\d+,\s*\[a\d+\](?:#?-?0x[\da-f]+)?$")
READ_WIDTH = {"b": 1, "bu": 1, "h": 2, "hu": 2, "w": 4}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    layout: str
    reference: str
    header: bytes = b""
    grade: str = "code-bounded"


def matrix(start, nx, ny, cell_bytes, reader, grade="code-bounded"):
    return Span(start, start + 2 + 2 * (nx + ny) + cell_bytes * nx * ny,
                f"{nx}x{ny}; two 16-bit axes; {8 * cell_bytes}-bit cells",
                reader, bytes((nx, ny)), grade)


def curve(start, n, reader):
    return Span(start, start + 2 + 4 * n, f"{n} knots and cells; 16-bit",
                reader, bytes((n, 0)))


def fixed(start, size, layout, reference):
    return Span(start, start + size, layout, reference)


def directory_field(start, size, layout, reference):
    return Span(start, start + size, layout, reference, grade="direct-read-only")


PRIORITY = tuple(
    Span(start, start + 144, "6x10; signed16 axis, unsigned8 axis, signed16 cells",
         f"{role}; 802CB9DE via 802870F2", b"\x06\x0a")
    for start, role in ((0x801A5BD2, "lower"), (0x801A5CF2, "upper"),
                        (0x801A6538, "state2"), (0x801A6658, "state1"))
)
REQUEST = matrix(0x801AC364, 10, 12, 2, "802D6B56/802D6B7E; 802D7C02 and inverse 80287A0A")
REQUEST2 = fixed(0x801BA01E, 256, "16x16 unsigned8 cells; external packed brackets",
                 "80154264 -> A01B9D1E; 80069928/992/9DE -> 8006C860; "
                 "axis producers 80068D48/80069518; axes 801BAA45/801BAA78")
MIXED = (*PRIORITY, REQUEST, REQUEST2)

# Bounds come from the indicated reader, not the next changed byte or XDF name.
CATALOG = (
    *MIXED,
    fixed(0x801B9E1E, 256, "16x16 unsigned8 cells; axes at 801BAA45/801BAA78",
          "80154264; 80069A1C/80069A20/80069A24/80069A30/80069A34 -> 8006C860"),
    fixed(0x801B9F1E, 256, "16x16 unsigned8 cells; axes at 801BAA45/801BAA78",
          "80154264; 800699FE/80069A02/80069A06/80069A12/80069A34 -> 8006C860"),
    fixed(0x801BAA45, 16, "16 external unsigned8 knots", "80068D2E/80068D3E/80068D48 -> 8006CA28"),
    fixed(0x801BAA78, 16, "16 external unsigned8 knots", "800685FC/8006861A and 8006950C/80069518 -> 8006CA28"),
    matrix(0x801B37B0, 6, 6, 2, "80282B14/80282B1A -> 802873F2"),
    matrix(0x801B3812, 20, 16, 1, "802F57A8/802F57B2 -> 80287692"),
    matrix(0x801B399C, 6, 6, 2, "80282A90/80282A96 -> 802873F2"),
    matrix(0x801B39FE, 20, 16, 1, "802F566C/802F5676 -> 80287692"),
    fixed(0x801B3B88, 36, "6x6 signed8 cells; axes at 801B3BF4/801B3C02",
          "802F695E/802F6964 -> 80287CC6; brackets at 802F6900/6926"),
    fixed(0x801B3BAC, 72, "6x6 unsigned16 cells; axes at 801B3BF4/801B3C02",
          "802F693A/802F694C -> 80287C3E; brackets at 802F6900/6926"),
    fixed(0x801B3BF4, 14, "count and six 16-bit knots", "802F6916/802F6926 -> 80288E92"),
    fixed(0x801B3C02, 14, "count and six 16-bit knots", "802F68F8/802F6900 -> 80288E92"),
    *(matrix(start, 10, 8, 1, f"{site} -> 80287692")
      for start, site in ((0x801B91C8, "8029C856"), (0x801B923E, "8029C810"),
                          (0x801B92B4, "8029C7CA"), (0x801B932A, "8029C784"),
                          (0x801B93A0, "8029C73E"), (0x801B9416, "8029C6FA"))),
    curve(0x8018FC02, 6, "802447D6/802447DE -> 802883B6"),
    curve(0x8018FC1C, 6, "802447CC/802447DE -> 802883B6"),
    curve(0x801849E6, 6, "8024EC62/8024EC66 -> 802884B4"),
    curve(0x80184A00, 6, "8024EC38/8024EC3C and 8024EC50/8024EC54 -> 802884B4"),
    matrix(0x8018FC36, 8, 8, 2, "80244828/8024482C -> 80286D32"),
    matrix(0x8018FCD8, 8, 8, 2, "8024480E/80244812 -> 80286D92"),
    *(matrix(start, 6, 3, 2, f"{site} -> 802874B2")
      for start, site in ((0x801AD304, "8027E2E4/8027E2EE"), (0x801AD33C, "8027E312/8027E316"),
                          (0x801AD374, "8027E2FE/8027E302"))),
    *(matrix(start, 3, 22, 2, f"{site} -> 80286D92")
      for start, site in ((0x801AD3AC, "8027E632/8027E638"), (0x801AD464, "8027E65C/8027E660"),
                          (0x801AD51C, "8027E648/8027E64C"), (0x801AD5D4, "8027E528/8027E532"))),
    matrix(0x801ABFF4, 10, 12, 2, "802D6B70/802D6B7E -> 80287572"),
    matrix(0x801AC230, 10, 6, 2, "802D78E0/802D790A -> 80287572"),
    fixed(0x8018A744, 6, "three external 16-bit cells", "802F30CC/802F30D8 -> 802895AE"),
    fixed(0x8018A74A, 6, "three external 16-bit knots", "802F30B8/802F30C8 -> 802895AE"),
    fixed(0x8018A752, 40, "20 external 16-bit cells", "802F31A8/802F31C0 -> 802895AE"),
    fixed(0x8018A77A, 40, "20 external 16-bit knots", "802F3194/802F31A4 -> 802895AE"),
    *(fixed(start, 16, "eight external 16-bit cells", f"{site} -> 802891E2")
      for start, site in ((0x8018A7B6, "802F3C40/802F3C44"), (0x8018A7C6, "802F3C20/802F3C24"),
                          (0x8018A7D6, "802F3BFE/802F3C06"))),
    *(fixed(start, 160, "8x10 external unsigned16 cells", f"{site} -> 802890C4")
      for start, site in ((0x8018A7E6, "802F3B42/802F3B4E"), (0x8018A886, "802F3B38/802F3B4E"),
                          (0x8018A926, "802F3B2E/802F3B4E"), (0x8018A9C6, "802F3AC2/802F3B4E"),
                          (0x8018AA66, "802F3AB0/802F3B4E"), (0x8018AB06, "802F3AA6/802F3B4E"))),
    fixed(0x8018ABA6, 12, "six external 16-bit cells", "802F36B6/802F36BA -> 802895AE"),
    fixed(0x8018AC0A, 12, "six external 16-bit knots", "802F36A8/802F36B2/802F36BA -> 802895AE"),
    *(fixed(start, 16, "eight external 16-bit cells", f"{site} -> 802895AE")
      for start, site in ((0x8018ABB2, "802F3A00/802F3A0C"), (0x8018ABC2, "802F39EA/802F3A0C"),
                          (0x8018ABD2, "802F39D4/802F3A0C"))),
    fixed(0x8018ABE2, 20, "ten external 16-bit knots", "802F3AF2/802F3B00 -> 802897AA"),
    fixed(0x8018ABF6, 20, "ten external 16-bit knots", "802F3A68/802F3A76 -> 802897AA"),
    fixed(0x8018AC16, 16, "eight external 16-bit knots", "802F3BFA/802F3C06 -> 802891E2"),
    fixed(0x8018AC26, 16, "eight external 16-bit knots", "802F3AD4/802F3AD8 -> 802897AA"),
    fixed(0x8018AC36, 16, "eight external 16-bit knots", "802F3A4A/802F3A4E -> 802897AA"),
    fixed(0x8018AC46, 16, "eight external 16-bit knots", "802F39D0/802F3A0C -> 802895AE"),
    fixed(0x8018AC62, 72, "6x6 external signed16 cells", "802F3F1E/802F3F32 -> 80288FB6"),
    fixed(0x8018ACAA, 12, "six external unsigned16 knots", "802F3EF8/802F3F08 -> 8028985E"),
    fixed(0x8018ACB6, 12, "six external unsigned16 knots", "802F3ED6/802F3EDE -> 8028985E"),
    fixed(0x8018AD42, 360, "12x15 external unsigned16 cells", "802F43AE/802F43C2 -> 802890C4"),
    fixed(0x8018AEAA, 12, "six external 16-bit cells", "802F4302/802F430E -> 8028951E"),
    fixed(0x8018AEB6, 24, "12 external unsigned16 knots", "802F4330/802F436C -> 8028985E"),
    fixed(0x8018AECE, 12, "six external unsigned16 knots", "802F42FE/802F430E -> 8028951E"),
    fixed(0x8018AEDA, 8, "four external 16-bit knots", "802F4228/802F4238/802F4244 -> 8028968A"),
    fixed(0x8018AEE2, 30, "15 external unsigned16 knots", "802F4388/802F4398 -> 8028985E"),
    fixed(0x8018AF06, 12, "six external 16-bit knots", "802F47F6/802F4828/802F4832 -> 802894A8"),
    fixed(0x8018AF12, 12, "six external 16-bit values", "802F474A/802F475A -> 80289434"),
    fixed(0x8018B348, 64, "4x8 unsigned16 indexed cells",
          "80224E2C/80224E44 dimensions; 80224E5E/80224E8C/80224E94 indexed read"),
    fixed(0x801B2F98, 6, "six external unsigned8 cells", "802F47F6/802F482E/802F4832 -> 802894A8"),
    fixed(0x801B2F9E, 6, "six external unsigned8 knots", "802F473A/802F4746/802F475A -> 80289434"),
    Span(0x801A47D8, 0x801A47E2, "four unsigned8 knots and cells",
         "802C9414/802C941A -> 80288B04", b"\x04\x00"),
    matrix(0x801AD1CC, 3, 12, 2, "8027E7BA/8027E7C0 -> 80286D92"),
    matrix(0x801AD962, 2, 12, 2, "8027F210/8027F238 -> 80286D92"),
    matrix(0x801ADA4C, 2, 12, 2, "8027F37E/8027F382 -> 80286D92"),
    matrix(0x801ADBB4, 2, 12, 2, "8027F514/8027F53C -> 80286F72"),
    matrix(0x801AE10C, 2, 62, 2, "8027F664/8027F684 -> 80286D92"),
    directory_field(0x801CEF9E, 1, "directory-backed unsigned8 field", "a9+30C; 800D36A6/800D36AA"),
    directory_field(0x801D95E8, 1, "directory-backed unsigned8 field", "a9+7E8; 8037A92A/8037A93C"),
    directory_field(0x801D1B0A, 2, "directory-backed unsigned16 field", "a9+43C/+1C; 80129338/80129340"),
    Span(0x8019A17A, 0x8019A194, "six 16-bit knots and cells",
         "count and adjacent scalar; reader open", b"\x06\x00", "layout-hypothesis"),
    matrix(0x801AF762, 6, 6, 2, "stock header, plausible axes and adjacent header; reader open",
           "layout-hypothesis"),
    matrix(0x801AF842, 6, 6, 2, "stock header, plausible axes and adjacent header; reader open",
           "layout-hypothesis"),
    matrix(0x801A2C42, 6, 6, 2, "stock header, plausible axes and adjacent header; reader open",
           "layout-hypothesis"),
    matrix(0x801ADB36, 6, 2, 2, "stock header, plausible axes and adjacent header; reader open",
           "layout-hypothesis"),
    matrix(0x8019B276, 6, 4, 2, "stock header and plausible axes; reader open",
           "layout-hypothesis"),
    Span(0x801CDC40, 0x801CDC7E, "5x4; 16-bit counts, axes and cells",
         "stock header and plausible axes; reader open", b"\x05\x00\x04\x00", "layout-hypothesis"),
)

GATE_A = (
    curve(0x8019A17A, 6, "802B75C8 -> 802884B4 count; 802884C0 first knot"),
    curve(0x8018FAFC, 6, "802434E6/EA -> 802884B4 count -> 802884DC last cell"),
    matrix(0x80184BAA, 14, 10, 2, "8024EA3A/8024EA3E -> 802873F2 (also 8024F14C, 802B7D3C)"),
    matrix(0x8019AA9A, 6, 6, 2, "8024DDB4/DDCC -> 802873F6/FA counts -> 80287B52 cell"),
    matrix(0x8019B276, 6, 4, 2, "8024E660 -> 80286DF6/FA counts -> 80287C60 cell"),
    curve(0x8019B374, 6, "8024DC50/8024DC58 -> 80288840 count and 16-bit knots/cells"),
    curve(0x8019B3DC, 4, "8024E0C8/8024E0CC -> 802883B6 count and 16-bit knots/cells"),
    curve(0x8019B3EE, 6, "8024D688/8024D68C -> 802883B6 count and 16-bit knots/cells"),
    matrix(0x801A2C42, 6, 6, 2, "802C7E0E -> 802873F6/FA counts -> 80287B52 cell"),
    Span(0x801A7F5A, 0x801A7F6E, "six signed16 knots and six unsigned8 cells",
         "802FCE28/802FCE30 -> 80288608", b"\x06\x00"),
    matrix(0x801ABD7C, 8, 8, 2, "802D6FBC/802D6FC4 -> 80286DF2"),
    matrix(0x801ADB36, 6, 2, 2, "8027F3FC -> 802874B6/BA counts -> 80287B52 cell"),
    Span(0x801AF07C, 0x801AF08A, "six unsigned8 knots and six unsigned8 cells",
         "802EBE08/802EBE0E -> 80288520", b"\x06\x00"),
    matrix(0x801AF762, 6, 6, 2, "802EC15E -> 802873F6/FA counts -> 80287B52 cell"),
    matrix(0x801AF842, 6, 6, 2, "802EC0C8/802EC0E6 -> 80286D36/3A counts -> 80287C60 cell"),
    Span(0x801B7A40, 0x801B7A54, "six signed16 knots and six signed8 cells",
         "802F6A4A/802F6A4E -> 80288442", b"\x06\x00"),
    fixed(0x801B9D1E, 64, "8x8; external U8 column and U16 row knots; U8 cells",
          "80068B46 -> 8006C88E; brackets via 8006A6A0/80068AE4"),
    fixed(0x801BD43A, 2332, "583x4-byte (u16,u16) diagnostic records",
          "a9+1E4 -> [a0]-29380 (800E2244); 8008D27C/8008D3CA/800E140A indexed via ROM u16 table 800598EA (682 entries, max 582)"),
    fixed(0x801BEB36, 22798, "11399x2-byte unsigned16 inhibition array",
          "a9+1F0 -> [a0]-32192 (8008FB24); 8008FC44/800E9010/800E980A indexed via ROM u16 offset table 80058668 (1522 entries, max 11399)"),
    directory_field(0x801CD524, 1, "descriptor-backed unsigned8 field",
                    "ROM descriptor 8004878C (base 80048504, stride 20); 803718E6/80371918/8037191A ld.bu"),
    directory_field(0x801CD564, 2, "descriptor-backed 16-bit field",
                    "ROM descriptor 80048790 (base 80048504, stride 20); 803718E6/8037196A/80371978 ld.h and +1 ld.bu"),
    directory_field(0x801CD884, 1, "directory-backed unsigned8 upper-clamp field",
                    "a9+258/+276; 80118492/801184FE ld.bu"),
    Span(0x801CDC40, 0x801CDC7E, "5x4; 16-bit counts, axes and cells",
         "a9+288; 8036BCAC/8036BCBC counts -> 800C3A9C first axis; 800C3406 cell",
         b"\x05\x00\x04\x00"),
    directory_field(0x801CEFA0, 2, "directory-backed signed16 field",
                    "a9+30C; 801440A2 nonzero gate -> 801440AA load -> 801440BA store D000003E"),
    Span(0x801D79E0, 0x801D7A3C, "8x4; 16-bit counts, axes and cells",
         "a9+704/+192; 8013421C/80134230/80134248 -> 800C1BA6 -> 800C2EC0",
         b"\x08\x00\x04\x00"),
    fixed(0x801D912C, 44, "4x11 unsigned8 cells; external axes at a9+7AC/+190 (11) and +202 (4)",
          "a9+7AC/+46; 800BAF16/800BAF60/800BAF6C -> 800C22A6; brackets via 800C1C12/800C1C36"),
    fixed(0x801D9158, 44, "4x11 unsigned8 cells; external axes at a9+7AC/+190 (11) and +202 (4)",
          "a9+7AC/+90; 800BAF16/800BAF82/800BAFA0 -> 800C22A6; brackets via 800C1C12/800C1C36"),
    fixed(0x801D91B1, 10, "ten indexed unsigned8 cells in default a9+7AC record",
          "800BAB74/7C/82; signed byte index 0..9"),
    directory_field(0x801D95EA, 2, "directory-backed 16-bit field",
                    "a9+7E8/+2; 8037B4EE/8037B504/8037B508 ld.bu +3 / ld.h +2"),
    directory_field(0x801D95EE, 2, "directory-backed 16-bit field",
                    "a9+7E8/+6; 8037B4EE/8037B50C/8037B510 ld.bu +7 / ld.h +6"),
    fixed(0x801DAA22, 16, "eight external unsigned16 cells; count 8 at a9+86C/+148",
          "a9+86C/+8; 80368C46/80368D16/80368D22 -> 800C1C9C; bracket via 80368C70/80368C80 -> 800C1BEE"),
    fixed(0x801DAA74, 38, "19 indexed 16-bit cells (index clamped < 19)",
          "a9+86C/+90; 80368A8E/80368B48/80368B82 addsc.a + ld.h"),
    directory_field(0x801DBB5C, 4, "directory-backed word formatted as hex",
                    "a9+978; 80367FC4/80368398 -> C00028BC -> 800CDCBC nibble formatter"),
    Span(0x801BB6A4, 0x801BB6A8, "stock subrange additive complement",
         "15 stock matches; field-specific reader open", grade="integrity"),
)

GATE_A_PROGRAM = {
    0x802B75C4: "d9443a5a6dfe7687", 0x802884B4: "094f42008f1f2000",
    0x802434E2: "91900148d944bcbf6d02e527", 0x802884DC: "09f2bef8",
    0x8024EA3A: "d944aae46d01dac4",
    0x8024DDB4: "d9449aaaae0591a00148d944bcba",
    0x8024DDCC: "6d0113cb", 0x8028744E: "1d007103",
    0x8024DC50: "91a00148d9ffe20ad94434db",
    0x8024E0C8: "d9ffe20ad9441cfb",
    0x8024D688: "d9ffe20ad9442efb",
    0x802FCE28: "91a00148d9ffe22ad944dad7",
    0x80288608: "09424200014201f68c40d9f3",
    0x802D6FBC: "ca7eee0591b00148d944fc5b",
    0x802EBE08: "7080d90f9530d9443c1f",
    0x80288520: "09424200014200360c40d93f",
    0x802F6A4A: "05c430a8d9448097",
    0x80288442: "09424200014201f68c40d9f3",
    0x801543C0: "3ad41b80",
    0x800E2244: "199f2470590ffc48",
    0x8008D27C: "9902fc48",
    0x8008D3CA: "990ffc48d9f2020090223b803ef00920",
    0x801543CC: "36eb1b80",
    0x8008FB24: "199f3070590f0098",
    0x8008FC44: "990f009801f501f609f1c008",
    0x8004878C: "24d51c8064d51c80",
    0x803718E6: "7b5000f81b4f50f8134121ff",
    0x80371918: "d8070cf0",
    0x8037196A: "d808",
    0x80371978: "8cf02cad0cf1",
    0x80154434: "70d71c80",
    0x80118492: "99921890",
    0x801184FE: "092f5448",
    0x801548E0: "20791d80",
    0x8013421C: "999c44c0",
    0x80134230: "d9c40030",
    0x80134248: "6dfcaf6c",
    0x800C1BA6: "9446094782081a76404f",
    0x80154988: "fe901d80",
    0x800BAF16: "999c6ce0",
    0x800BAF60: "d9c42e00",
    0x800BAF6C: "6d009d39",
    0x800BAF82: "d9c41a10",
    0x800BAFA0: "6d008339",
    0x800C22A6: "8f051ff08f061f0003f40a00014000461442",
    0x800BAB62: "09210008bf0115008b110000d9027659da0b999f6ce07ff0080001f100f68c2009f07328",
    0x800BABA0: "910000fcd9fffc830800ba408b80e0f46e20",
    0x800BABD2: "09f06828", 0x800BAC10: "09f05d28",
    0x800BAC2C: "e20f8fbf3f000b0220f08b0f40f3323f",
    0x801549C4: "e8951d80",
    0x8037B4EE: "999c68f0",
    0x8037B504: "0cc324ff8cc13c040cc724ff8cc3",
    0x80154A48: "1aaa1d80",
    0x80368C46: "999dac10",
    0x80368D16: "d9d40800",
    0x80368D22: "6deabdc7",
    0x80368A8E: "9993ac10",
    0x80368B48: "da13",
    0x80368B82: "d93f1a1050ff8cf0",
    0x8024E64A: "d944369b", 0x8024E660: "6d01c9c3", 0x80286DF6: "1444025909484108",
    0x80286E4E: "1d00f806",
    0x802C7E06: "d944c212", 0x802C7E0E: "6dfdf2fa", 0x802873F6: "1444025909484108",
    0x8027F3F4: "d944b6cd", 0x8027F3FC: "6d005b40", 0x802874B6: "1444025909484108",
    0x802EC14E: "d94462df", 0x802EC15E: "6dfc4ad9",
    0x802EC0C4: "d944821f6dfc35d6", 0x802EC0E2: "d944821f6dfc26d6",
    0x80286D36: "1444025909484108", 0x80287B52: "8802", 0x80287C60: "09f2c008",
    0x8036BC98: "999c08a0", 0x8036BCAC: "09f6c008", 0x8036BCBC: "09f7c008",
    0x8036BCC8: "6dea78bb", 0x800C3406: "09f2c008",
    0x8014409E: "999f0cc00cf0df0f4f0282008cf1", 0x801440BA: "25df3e08",
    0x80367FBE: "999fb85000004810910000fc59f0bc22",
    0x80368392: "999fb85000004cf1910000fc59ffbc22", 0x800CDCBC: "192fbc22",
    0x80154268: "bcaa1ba0", 0x80154274: "b4ae1ba0",
    0x80068A10: "99940c20", 0x80068AC6: "3b800050", 0x80068ACE: "b024",
    0x80068AE4: "6d00751f", 0x80068B34: "022519c4c8763b80006099940820",
    0x80068B46: "6d008d1e", 0x80068B5E: "34e2",
    0x8006A642: "999f18203b800050", 0x8006A652: "d9f40300",
    0x8006A6A0: "6d00c411", 0x8006A6AC: "59f2c876",
}


def hx(value):
    return f"0x{value:08X}"


def stock(packages):
    program, spans, _ = package_record(
        packages, "1a84", "029_040_001", ("program", "descriptor", "program", "descriptor"))
    for address, expected in (
        (0x80154264, "1e9d1ba0"), (0x80069928, "999c0820"),
        (0x80154464, "1ada1c80"), (0x801544E8, "9eef1c80"), (0x80154B54, "58bb1d80"),
        (0x80069992, "d9c400c0"), (0x8006999E, "3b000160"), (0x800699DE, "6d004117"),
        (0x8006C886, "03f60a55"), (0x8006C88E, "0c40"),
        (0x80068D3E, "d944e740"), (0x80068D6C, "5942dc66"),
        (0x8006950C, "d944da50"), (0x8006955A, "5932e866"),
        *GATE_A_PROGRAM.items(),
    ):
        expected_bytes = bytes.fromhex(expected)
        if read_mapped(program, spans, address, len(expected_bytes)) != expected_bytes:
            raise ValueError(f"{hx(address)}: mapped program evidence differs")
    payloads = {}
    for identifier in FACTORIAL_IDS:
        binary, spans, record = package_record(packages, identifier, VERSION,
                                                ("calibration", "descriptor"))
        expected_gearbox = "HG" if identifier in ("260a", "38a8") else "DKG"
        if (record["market"], record["gearbox"]) != ("EU6", expected_gearbox):
            raise ValueError(f"{identifier}: unexpected five-way identity")
        payloads[identifier] = read_mapped(binary, spans, START, END - START)
        row_knots = unpack_from("<8H", read_mapped(binary, spans, 0x801BAABE, 16))
        column_knots = read_mapped(binary, spans, 0x801BAEB7, 8)
        if any(a >= b for axis in (row_knots, column_knots) for a, b in zip(axis, axis[1:])):
            raise ValueError(f"{identifier}: nonascending Gate A 8x8 grid knots")
    return payloads


def action(values):
    gearbox, relation, differs = calibration_signature(*values)
    if gearbox != "no-gearbox-contrast":
        return "retain"
    if not differs:
        return "equal"
    return COMP if relation == "competition-shared" else CSL


def slice_stock(payloads, first, last):
    return {key: data[first - START:last - START] for key, data in payloads.items()}


def exact_knots(span, raw, payload):
    if span in PRIORITY:
        xs, ys = unpack_from("<6h", raw, 2), raw[14:24]
        return {(x, y): lookup(raw, x, y) for x, y in product(xs, ys)}
    if span == REQUEST:
        xs = unpack_from("<10H", raw, 2)
        ys = unpack_from("<12h", raw, 22)
        return dict(zip(product(xs, ys), unpack_from("<120H", raw, 46), strict=True))
    if span == REQUEST2:
        xs = payload[0x801BAA45 - START:0x801BAA55 - START]
        ys = payload[0x801BAA78 - START:0x801BAA88 - START]
        if any(a >= b for axis in (xs, ys) for a, b in zip(axis, axis[1:])):
            raise ValueError("Expected strictly ascending unsigned request axes")
        return {(x, y): cell for (y, x), cell in zip(product(ys, xs), raw, strict=True)}
    raise ValueError(f"{hx(span.start)}: no mixed-object decoder")


def mixed_rows(payloads):
    for start in (0x801BAA45, 0x801BAA78):
        if len(set(slice_stock(payloads, start, start + 16).values())) != 1:
            raise ValueError(f"{hx(start)}: expected the same request axis in all five controls")
    for span in MIXED:
        data = slice_stock(payloads, span.start, span.end)
        if any(not raw.startswith(span.header) for raw in data.values()):
            raise ValueError(f"{hx(span.start)}: unexpected mixed-object header")
        hg, csl = data["260a"], data["4911"]
        actions = Counter(action(values) for values in zip(*data.values(), strict=True))
        base_knots = exact_knots(span, hg, payloads["260a"])
        csl_knots = exact_knots(span, csl, payloads["4911"])
        common = sorted(base_knots.keys() & csl_knots.keys())
        differences = [key for key in common if base_knots[key] != csl_knots[key]]
        witness = (f"{differences[0]}: {base_knots[differences[0]]} -> {csl_knots[differences[0]]}"
                   if differences else "")
        width = 1 if span == REQUEST2 else 2
        cell_start = 0 if span == REQUEST2 else 46 if span == REQUEST else 24
        yield dict(
            start=hx(span.start), end_exclusive=hx(span.end), layout=span.layout, reader=span.reference,
            mask_bytes=actions["retain"], competition_shared_bytes=actions[COMP],
            csl_specific_bytes=actions[CSL],
            direct_changed_bytes=sum(a != b for a, b in zip(hg, csl, strict=True)),
            same_index_cells_changed=sum(hg[i:i + width] != csl[i:i + width]
                                         for i in range(cell_start, len(hg), width)),
            common_raw_knots=len(common) if common else "",
            changed_at_common_raw_knots=len(differences) if common else "",
            matched_raw_input_witness=witness,
            decision="retain complete 260a object; dependency/activation proof open",
            **{f"sha256_{key}": sha256(raw) for key, raw in data.items()},
        )


def candidate_rows(mapping_csv, payloads, catalog=CATALOG):
    spans = sorted(catalog, key=lambda span: span.start)
    previous_end = START
    for span in spans:
        if not previous_end <= span.start < span.end <= END:
            raise ValueError(f"{hx(span.start)}: overlapping or out-of-range reviewed object")
        for key, raw in slice_stock(payloads, span.start, span.end).items():
            if not raw.startswith(span.header):
                raise ValueError(f"{key}/{hx(span.start)}: stock object header differs")
        previous_end = span.end
    totals = Counter()
    previous_end = START
    for row in csv.DictReader(pinned_file(mapping_csv, MAP_HASH).decode().splitlines()):
        kind = row["mapping_action"]
        if row["outside_registered_storage"] != "True" or kind not in EXPECTED:
            continue
        first, last = (int(row[col], 16) for col in ("target_start", "target_end_exclusive"))
        if not previous_end <= first < last <= END or last - first != int(row["byte_count"]):
            raise ValueError(f"{hx(first)}: invalid frozen workset interval")
        previous_end = last
        data = slice_stock(payloads, first, last)
        if any(action(values) != kind for values in zip(*data.values(), strict=True)):
            raise ValueError(f"{hx(first)}: frozen workset differs from the five stock controls")
        cuts = {first, last}
        cuts.update(bound for span in spans for bound in (span.start, span.end) if first < bound < last)
        points = sorted(cuts)
        for lo, hi in zip(points, points[1:]):
            owner = next((span for span in spans if span.start <= lo < span.end), None)
            totals[kind] += hi - lo
            yield dict(
                start=hx(lo), end_exclusive=hx(hi), bytes=hi - lo, baseline_class=kind,
                classification=owner.grade if owner else "unresolved",
                object_start=hx(owner.start) if owner else "",
                object_end_exclusive=hx(owner.end) if owner else "",
                layout=owner.layout if owner else "", reader=owner.reference if owner else "",
                decision="retain-260a; not an approved transfer",
            )
    if totals != EXPECTED:
        raise ValueError(f"Unexpected uncatalogued workset: {totals}")


def fixed_read_spans(references, candidates):
    unknown = {address for row in candidates if row["classification"] == "unresolved"
               for address in range(int(row["start"], 16), int(row["end_exclusive"], 16))}
    found = defaultdict(dict)
    with references.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["image_sha256"] != CSL_IMAGE_HASH:
                raise ValueError(f"{references}: unexpected reference image")
            if row["reference_type"] != "READ":
                continue
            source, target = (int(row[col], 16) for col in ("source", "target"))
            if not any(first <= source < last for first, last in PROGRAM_TARGETS[::2]):
                continue
            match = DIRECT_LOAD.fullmatch(row["instruction"])
            if not match:
                continue
            width = READ_WIDTH[match[1]]
            if START <= target and target + width <= END:
                found[target].setdefault(width, []).append(row)
    intervals = [(start, start + width) for start, widths in found.items() for width in widths]
    coverage = Counter(address for first, last in intervals for address in range(first, last))
    evidence, fields = [], []
    for first, last in sorted(intervals):
        addresses = range(first, last)
        if not unknown.intersection(addresses) or any(coverage[address] != 1 for address in addresses):
            continue
        if any(first < span.end and span.start < last for span in CATALOG):
            continue
        records = found[first][last - first]
        row = min(records, key=lambda row: (int(row["source"], 16), row["instruction"]))
        evidence.append(row)
        fields.append(Span(first, last, f"{8 * (last - first)}-bit fixed-width read",
                           f"{row['source']} {row['instruction']}", grade="direct-read-only"))
    return fields, evidence


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def gate_a_rows(baseline, reviewed):
    by_byte = {address: row for row in reviewed
               for address in range(int(row["start"], 16), int(row["end_exclusive"], 16))}
    workset = [row for row in baseline if row["classification"] != "code-bounded"]
    if len(workset) != 313 or sum(row["bytes"] for row in workset) != 492:
        raise ValueError("Unexpected original Gate A workset")
    for row in workset:
        start, end = int(row["start"], 16), int(row["end_exclusive"], 16)
        result = by_byte[start]
        if any(by_byte[address] is not result for address in range(start, end)):
            raise ValueError(f"{row['start']}: split Gate A trace row")
        yield dict(result, **{"start": row["start"], "end_exclusive": row["end_exclusive"],
                              "bytes": row["bytes"], "original_grade": row["classification"],
                              "trace_outcome": result["reader"] or
                              "No confirmed reader in bounded CSL reference sweep; computed paths open"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--swfl", type=Path, default=ROOT / "bmw-ecu-archive/psdzdata/swe/swfl")
    parser.add_argument("--map", type=Path, default=EVIDENCE / "calibration-five-way-map.csv")
    parser.add_argument("--references", type=Path, default=EVIDENCE / "uncatalogued-direct-reads.csv",
                        help="full CSL Ghidra reference export or its retained fixed-read subset")
    parser.add_argument("--output-dir", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    payloads = stock(args.swfl)
    mixed = list(mixed_rows(payloads))
    preliminary = list(candidate_rows(args.map, payloads))
    fields, references = fixed_read_spans(args.references, preliminary)
    if not references:
        raise ValueError("No fixed-read evidence survived the review")
    baseline = list(candidate_rows(args.map, payloads, (*CATALOG, *fields)))
    candidates = list(candidate_rows(args.map, payloads, (
        *(span for span in CATALOG if span.grade != "layout-hypothesis"), *fields, *GATE_A)))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write(args.output_dir / "mixed-object-boundaries.csv", mixed)
    write(args.output_dir / "uncatalogued-object-classification.csv", candidates)
    write(args.output_dir / "uncatalogued-direct-reads.csv", references)
    write(args.output_dir / "gate-a-reader-trace.csv", list(gate_a_rows(baseline, candidates)))
    totals = Counter()
    for row in candidates:
        totals[row["classification"], row["baseline_class"]] += row["bytes"]
    for (grade, kind), count in sorted(totals.items()):
        print(f"{grade}: {kind}: {count}")


if __name__ == "__main__":
    main()
