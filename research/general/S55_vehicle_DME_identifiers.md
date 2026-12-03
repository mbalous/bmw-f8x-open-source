# Vehicle DME identifiers and S55 binary comparison

## Vehicle

The owner reports a 2014 F82 M4 with an S55 engine and a 6-speed manual
transmission, currently not tuned, running calibration `BG2_HG_EU6` /
`260a` / `510_S55_BG2_EU6_254`. On 2026-12-03 the owner confirmed that
the vehicle's calibration ID is verified as `260a`; the verification method
and full version were not provided in that confirmation. The vehicle,
including the DME, was updated to a 2022 I-Step using ISTA. The following
connected-DME identifiers were previously supplied by the owner; only the
calibration ID `260a` has been specifically confirmed in the new report:

| Component | Identifier and version |
|---|---|
| Bootloader | `00001a83-010.059.002` |
| Software | `00001a84-029.040.001` |
| Calibration | `0000260a-029.040.254` |
| Coding | `00000b0a-000.115.002` |

## Comparison with local binaries

The file names in the table are the original analysis aliases; the corresponding
images are in `bmw/` under their embedded variant labels with a `.bin` suffix.
All four 4 MiB files contain identifiers matching the reported bootloader
and software versions. Their apparent calibration identifiers differ from
the reported `0000260a-029.040.254`:

| File | Embedded calibration identifier | Embedded variant label |
|---|---|---|
| `Base.bin` | `0000260b-029.040.254` | `510_S55_BG2_EU6_DKG_254` |
| `ZCP.bin` | `000038aa-029.040.254` | `510_S55_Comp_EU6_DKG_254` |
| `CS.bin` | `00004911-029.040.254` | `510_S55_CSL_EU6_DKG_254` |
| `GTS.bin` | `000038b0-029.040.254` | `510_S55_GTS_EU6_DKG_254` |

All four variant labels contain `DKG`, while the owner's car is a manual.
That makes transmission configuration a plausible explanation for the
`260a` versus `260b` difference, but the identifiers alone do not prove it.
No reliable match for the reported coding identifier was established.

The subsequently supplied PSdZData `260a` XML explicitly labels that
calibration `HG-EU6`, while `260b` is labeled `DKG-EU6`. Both reference
program `1a84-029.040.001`. The
[manual-versus-CS gap analysis](../differences/S55_manual_CS_gap_analysis.md)
compares those packages with `4911` and Competition controls. The verified
vehicle ID matches the package ID, but does not establish its exact version,
installed bytes or live operating state.

The file metadata contains the following byte sequences at the same offsets
in all four files. The final three bytes are the reported version components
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

Matching identifiers do not establish that the actual bytes in the car
match a file, that the DME is unlocked, or that a file is suitable for the
car. Do not flash a DKG file to the manual car on the basis of these matches.
The owner's generated stock file, if available, could be compared with the
local files; an MHD-generated stock file is not necessarily a readout of the
currently installed calibration.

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
preserved. Neither the matches nor this layout establish the car's bytes.

To reproduce the comparisons without modifying an image, from the repository
root:

```sh
python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

names = ("510_S55_BG2_EU6_DKG_254.bin", "510_S55_Comp_EU6_DKG_254.bin")
images = {name: (Path("bmw") / name).read_bytes() for name in names}
packages = Path("bmw/swe/swfl")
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
for path in sorted(Path("bmw").glob("*.bin")):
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
