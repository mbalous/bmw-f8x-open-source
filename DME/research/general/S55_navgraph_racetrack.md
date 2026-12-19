# S55 NavGraph road type (`Rennstrecke`)

In the Base BG2 EU6 DKG image, the current-segment road type reaches a BMW-layer
RAM byte unchanged. The value `24` follows the same receive and copy path as the
other road types. The static trace did not identify a reader of the BMW-layer
byte that changes an engine-control decision.

## Target and sources

- Full image: `bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin`, SHA-256
  `c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2`.
- Program `6MC9ED0B`, SWFL `00001a84` `029.040.001`; Base EU6 DKG calibration
  SWFL `0000260b` `029.040.254`. All XML-mapped segments in those two local
  packages match the image byte-for-byte. The addresses below use the full
  image mapped at `0x80000000`.
- Bosch `6MC2DL0B;0` PVER [pp. 1605–1607](../../bmw-ecu-archive/pver/6MC2DL0B.pdf#page=1605)
  identifies slot `252.2.4`, `Com_stTypRoadNav_FX`, `24 = Rennstrecke`, and the
  two adjacent fields used to cross-check the frame. Figure 5690 on
  [p. 6926](../../bmw-ecu-archive/pver/6MC2DL0B.pdf#page=6926) shows the copy to
  `TypStreetNavgrph2` in `LAYTHSVEH`; the symbol index on
  [p. 8964](../../bmw-ecu-archive/pver/6MC2DL0B.pdf#page=8964) lists no further
  Bosch reference to the export.

## Current segment: slot 252, base cycle 2, repetition 4

| Address | Evidence in the target |
| --- | --- |
| `0x80036AA0` | 20-byte E-Ray receive record, physical buffer 57. Slot 252 at `+6`, encoded cycle `6` at `+9` (repetition 4 + base cycle 2), length 8 at `+10`, and pointer `0xD000FA6C` at `+16`. The driver constructs the message-buffer header at `0x8009AE2C` using `0x8009ADB0`. |
| `0x8009EBDE–0x8009EBEE` | Initializes `0xD000FA6C`, receive descriptor index 44 (`0xD000F90C + 44 × 8`). Its data pointer at `+4` is `0xD001457B`; its configured length is 8. `0x8009B522` gets the pending data from E-Ray via `0x8009C04C`. |
| `0x80037D98`, `0x80038EA8` | The 48-byte frame-manager record at index 44 points to three signal descriptors, at `0x8003B278`, `0x8003B250`, and `0x8003B228`. They decode road type (bit 35, width 5), segment length (bit 40, width 8), and posted speed class (bit 59, width 5), respectively. |
| `0x801013D0`, `0x801015CC` | The generic unpacker copies a pending payload through `0x8009D312`, masks and shifts the configured bitfield, and writes the byte to the descriptor's destination. The road-type descriptor has no conversion or per-signal callback. For a valid full-length frame the write is `D0003F25 = (payload[4] >> 3) & 0x1F`, regardless of whether the result is 24. |
| `0x800B6BCC–0x800B6BD6` | Copies `0xD0003F25` into interface byte `0xD0003C22`; equivalent copies at `0x800B7E8E` and `0x800B8FDC`. `0x800B5870` copies in the opposite direction in a separate routine. |
| `0x8013B6FA–0x8013B70C` | Copies `0xD0003C22` into `0xD0008264`, consistent with the `TypStreetNavgrph2` export in the PVER. Equivalent copies are at `0x80355C44`, `0x80355EDC`, and `0x80356260`. |

The address scan checked encoded direct operands for these bytes, displacements
relative to the application `a0 = 0xD0008E00`, and full-address literals. It found
copy sites and initialization, but no direct downstream reader of `0xD0008264`.
It does not rule out computed accesses or show which frames a particular car
receives on the road. The speed-limit field is decoded independently; it is not
part of the `24` road-type value.

## Separate look-ahead profile

The PVER [pp. 1609–1612](../../bmw-ecu-archive/pver/6MC2DL0B.pdf#page=1609)
also defines `24` in the road-type profile, selected by profile type `2`.
The target's slot `239.0.2` entry at `0x80036A14` maps to frame-manager record
6 at `0x80037678`. Its three generic 6-bit segment fields (bits 8, 24 and 40)
are unpacked to `0xD0003B44`–`0xD0003B46` and copied to
`0xD00081B5`–`0xD00081B7` by the same BMW-layer adapter. Receipt also sets a
flag at `0xD0000A12` bit 6 via `0x8013ED0E`; that hook does not test the profile
type or any segment value. The static trace found no racetrack-specific action
on this path either.

The matching `Base.bin` in `bmw-ecu-archive/ghidra/S55_Ghidra.gpr` has saved
function names and `S55 NavGraph` bookmarks for the receive and copy paths.
