# Vehicle DME identifiers and S55 binary comparison

## Vehicle

The owner reports a 2014 F82 M4 with an S55 engine and a 6-speed manual
transmission. The vehicle, including the DME, was updated to a 2022 I-Step
using ISTA. The following connected-DME identifiers were supplied by the
owner; they have not been independently read from the car:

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
compares those packages with `4911` and Competition controls; package
identification still does not independently establish the live car's state.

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
currently flashed tune.

The existing [Base-versus-CS research](../differences/S55_CS_comparison_research.md) provides
a detailed analysis of those two files, including its limitations.
The [Sport torque-map follow-up](../driver-modes/S55_sport_torque_map_research.md) compares
the reported map addresses and related code across all four local images.

## File hashes

| File | SHA-256 |
|---|---|
| `Base.bin` | `c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2` |
| `ZCP.bin` | `d09f22bde16eb4040ca1bd76f35db327b510e656f1e465102df4a1a617bb7528` |
| `CS.bin` | `18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89` |
| `GTS.bin` | `e4a6602efc1a0df9c1fc36438ae0e942ca0a7b502658b1946a91ed9503268dad` |
