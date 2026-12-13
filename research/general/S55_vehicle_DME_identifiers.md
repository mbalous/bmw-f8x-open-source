# Stock S55 DME identifiers and binary comparison

## Comparison with local binaries

The file names in the table are the original analysis aliases; the corresponding
images are in `bmw-ecu-archive/dme_bin/` under their embedded variant labels with a `.bin` suffix.
All four 4 MiB files contain the same bootloader and software identifiers
shown below. Their embedded calibration identifiers differ:

| File | Embedded calibration identifier | Embedded variant label |
|---|---|---|
| `Base.bin` | `0000260b-029.040.254` | `510_S55_BG2_EU6_DKG_254` |
| `ZCP.bin` | `000038aa-029.040.254` | `510_S55_Comp_EU6_DKG_254` |
| `CS.bin` | `00004911-029.040.254` | `510_S55_CSL_EU6_DKG_254` |
| `GTS.bin` | `000038b0-029.040.254` | `510_S55_GTS_EU6_DKG_254` |

The PSdZData XML identifies `260a` as `HG-EU6` and `260b` as `DKG-EU6`;
both reference program `1a84-029.040.001`. The four local full images are
DKG references, not the manual baseline. The
[manual-versus-CS gap analysis](../differences/S55_manual_CS_gap_analysis.md)
compares the stock manual `260a` package with `4911` and Competition controls.

The [static input manifest](../differences/s55-manual-csl-evidence/transfer/static-transfer-review.json)
records all 15 package identities, hashes, developer comments and four mapped
full-image hashes. Embedded variant text matches the developer-comment suffix
after `6MC9ED0B#`; notably the Competition holdout byte `0x801D2CA1`
is the final `4` in the longer DKG label versus manual zero padding.

The file metadata contains the following byte sequences at the same offsets
in all four files. The final three bytes are the version components
encoded as hexadecimal bytes: for example, `1d 28 fe` corresponds to
`029.040.254`.

| File offset | Bytes | Interpretation |
|---|---|---|
| `0x3FFD8F` | `00 00 1a 83 0a 3b 02` | Bootloader identifier and version |
| `0x3FFD01` | `00 00 1a 84 1d 28 01` | Software identifier and version |
| `0x1FFD01` | Varies by file | Apparent calibration identifier and version |

The metadata at `0x1FFD01` is:

| File | Raw bytes |
|---|---|
| `Base.bin` | `00 00 26 0b 1d 28 fe` |
| `ZCP.bin` | `00 00 38 aa 1d 28 fe` |
| `CS.bin` | `00 00 49 11 1d 28 fe` |
| `GTS.bin` | `00 00 38 b0 1d 28 fe` |

A shared program identifier does not establish compatibility between DKG
and manual calibrations.

### Reported `260a` car versus `38ae` listing

A user-reported DME identification lists matching registered and connected
bootloader `1a83-010.059.002`, program `1a84-029.040.001`, calibration
`260a-029.040.254`, and coding `0b0a-000.115.002`. The proposed listing
reports the same bootloader and program but calibration `38ae-029.040.254`.
Stock package labels identify these as Base manual EU6 and Competition DKG
US respectively; the listing does not establish that its calibration bytes
are stock, or that the car's reported identifier reflects unmodified bytes.

Comparing the stock packages by XML-mapped target segments, `260a` versus
`38ae` differs in 9,452 bytes in `0x80180000..0x801FFBFF` and 152 in the
descriptor/signature segment `0x801FFD00..0x801FFFFF`. For context,
`260a` versus Competition manual EU6 `38a8` differs by 3,246 and 144
respectively. These are byte counts, not independent changes or a measure of
performance. The [shift table comparison](../driver-modes/S55_shift_selector_research.md)
shows one transmission-associated difference shared across the manual and
DKG stock controls, including `38ae`; runtime effects remain unproven.
Neither shared IDs nor these comparisons establish flash compatibility,
emissions suitability, performance, or safety for the reported vehicle.

The user also supplied a listing for `260b-029.040.254` with the same
`1a83` bootloader and `1a84` program as the reported car. The stock `260b`
package is Base DKG EU6, rather than the car's reported Base manual EU6
`260a`. Their XML-mapped calibration and descriptor segments differ in
4,913 and 147 bytes respectively; the same caveats about actual bytes,
runtime behavior, and suitability apply.

Another listing reports ROM `037570`, bootloader `5ba6-011.019.001`,
program `5ba8-019.070.001`, and calibration `5ae8-019.070.037`.
The [local binary index](../../xdf/F%20series%20S55/BIN_INDEX.md) contains
an S55 image with the same bootloader and program, but calibration `5abe`,
not `5ae8`. Its US/manual label therefore cannot identify the listing's
gearbox or market. The local index reports `5ba8` and the car's `1a84` as
different code bases. No `5ae8` package or listing binary was available
for this comparison, so neither its calibration contents nor vehicle
compatibility are established.

The existing [Base-versus-CS research](../differences/S55_CS_comparison_research.md) provides
a detailed analysis of those two files, including its limitations.
The [Sport torque-map follow-up](../driver-modes/S55_sport_torque_map_research.md) compares
the reported map addresses and related code across all four local images.

## Base and Competition images and SWFL packages

Both full images are 4 MiB. The XML-mapped bytes of program `1a84` and
calibration `260b` match the Base image; `1a84` and calibration `38aa`
match the Competition image. Neither full image is simply a concatenation
of those packages. Comparing bytes at the target addresses in the package
XMLs gives:

| Package | XML-mapped target span | Differences vs Base | Differences vs Competition |
|---|---|---:|---:|
| Program `1a84-029.040.001` | `0x80020000–0x8017FBFF` | 0 | 0 |
| Program `1a84` | `0x8017FD00–0x8017FFFF` | 0 | 0 |
| Program `1a84` | `0x80220000–0x803FFBFF` | 0 | 0 |
| Program `1a84` | `0x803FFD00–0x803FFFFF` | 0 | 0 |
| Base DKG calibration `260b-029.040.254` | `0x80180000–0x801FFBFF` | 0 | 3,252 |
| Base DKG calibration `260b` | `0x801FFD00–0x801FFFFF` | 0 | 148 |
| Competition DKG calibration `38aa-029.040.254` | `0x80180000–0x801FFBFF` | 3,252 | 0 |
| Competition DKG calibration `38aa` | `0x801FFD00–0x801FFFFF` | 148 | 0 |

These are individual byte differences; the final calibration segment
contains descriptor/signature metadata. In either matching pair, the XML
segments cover 3,931,392 bytes; the other 262,912 bytes are outside those
segments. The following ranges are identical across all four local full
images:

| Uncovered target span | Contents |
|---|---|
| `0x80000000–0x8000FFFF` | 65,536 bytes including metadata and code; 57,955 are nonzero |
| `0x80010000–0x8001FFFF` | 65,536 zero bytes |
| `0x8017FC00–0x8017FCFF` | 256 zero bytes |
| `0x801FFC00–0x801FFCFF` | 256 zero bytes |
| `0x80200000–0x8021FFFF` | 131,072 zero bytes |
| `0x803FFC00–0x803FFCFF` | 256 zero bytes |

### Bootloader evidence and limitations

The first 64 KiB appears to contain the bootloader. Its initial header
declares the inclusive range `0x80000000–0x8000FBFF` and a pointer to the
next header at `0x80020000`; see the
[memory-map trace](../differences/S55_CS_comparison_research.md#memory-map).
The byte sequence `00 00 1a 83 0a 3b 02` occurs at offsets `0x25` and
`0xFD01`, matching identifier `00001a83-010.059.002`. Starting at
`0x80000232`, the region also decodes as plausible TriCore instructions,
including calls to addresses in the same region.

This is evidence of bootloader-related code and metadata, not an independent
verification against a `1a83` package or proof of its complete boundaries
or functions. The SHA-256 of the entire first 128 KiB in each local image
is `37844a257282cafbb9a2c2daeb4510e3d4b4fbe0131fc575bdcd88183abff814`.
Zeros in these files do not establish physical flash contents or whether a
tool supplied padding. Package source offsets are not full-image offsets:
each XML segment must be placed at its declared target address, with gaps
preserved. Neither the matches nor this layout establishes what is installed
on a particular DME.

To reproduce the comparisons without modifying an image, from the repository
root:

```sh
python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

names = ("510_S55_BG2_EU6_DKG_254.bin", "510_S55_Comp_EU6_DKG_254.bin")
images = {name: (Path("bmw-ecu-archive/dme_bin") / name).read_bytes() for name in names}
packages = Path("bmw-ecu-archive/psdzdata/swe/swfl")
covered = bytearray(len(images[names[0]]))
for ident, version in (("1a84", "029_040_001"), ("260b", "029_040_254"),
                       ("38aa", "029_040_254")):
    stem = f"swfl_0000{ident}"
    data = (packages / f"{stem}.bin.{version}").read_bytes()
    segments = ET.parse(packages / f"{stem}.xml.{version}").findall(
        ".//{*}FLASH-SEGMENT")
    assert segments
    for segment in segments:
        def addr(name):
            return int(segment.findtext(f"{{*}}{name}"), 16)
        first, last = addr("SOURCE-START-ADDRESS"), addr("SOURCE-END-ADDRESS")
        target, end = addr("TARGET-START-ADDRESS"), addr("TARGET-END-ADDRESS")
        offset = target - 0x80000000
        assert last - first == end - target
        assert 0 <= first <= last < len(data)
        source = data[first:last + 1]
        for name, image in images.items():
            assert 0 <= offset <= end - 0x80000000 < len(image)
            dest = image[offset:offset + len(source)]
            print(name, ident, f"{target:#x}–{end:#x}",
                  sum(a != b for a, b in zip(source, dest)), "different bytes")
        if ident in ("1a84", "260b"):
            covered[offset:offset + len(source)] = b"\1" * len(source)
print("Bytes outside 1a84 + 260b segments:", covered.count(0))

base = images[names[0]]
ranges = ((0, 0x20000), (0x17FC00, 0x17FD00), (0x1FFC00, 0x1FFD00),
          (0x200000, 0x220000), (0x3FFC00, 0x3FFD00))
for path in sorted(Path("bmw-ecu-archive/dme_bin").glob("*.bin")):
    image = path.read_bytes()
    assert len(image) == len(base)
    print(path.name, "uncovered ranges match Base:",
          all(image[first:last] == base[first:last] for first, last in ranges))
for first, last in ranges:
    print(f"{0x80000000 + first:#x}–{0x80000000 + last - 1:#x}",
          "nonzero bytes:", sum(byte != 0 for byte in base[first:last]))
print("First 64 KiB nonzero bytes:", sum(byte != 0 for byte in base[:0x10000]))
print("First 128 KiB SHA-256:", sha256(base[:0x20000]).hexdigest())
print("Header range:", *(hex(value) for value in struct.unpack_from("<II", base, 0x38)))
print("Next header:", hex(struct.unpack_from("<I", base, 0x08)[0]))
print("Bootloader ID bytes at 0x25 and 0xFD01:",
      base[0x25:0x2C].hex(), base[0xFD01:0xFD08].hex())
PY
```

## File hashes

| File | SHA-256 |
|---|---|
| `Base.bin` | `c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2` |
| `ZCP.bin` | `d09f22bde16eb4040ca1bd76f35db327b510e656f1e465102df4a1a617bb7528` |
| `CS.bin` | `18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89` |
| `GTS.bin` | `e4a6602efc1a0df9c1fc36438ae0e942ca0a7b502658b1946a91ed9503268dad` |
