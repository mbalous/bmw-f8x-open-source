# F series S55 - bin index

Every file ID in this folder has three files:

- `<ID>.xdf` - the TunerPro definition.
The paired images are under `bmw-ecu-archive/dme_bin/xdf-companions/` in
the initialized archive submodule; only the XDF definitions live here.

- `<ID>_original.bin` - 4 MiB full-flash image (Bosch MEVD17.2.G DME).
- `<ID>_MapSwitchBase.bin` - the same image with one contiguous ~44 KB block of
  the calibration area rewritten (see [MapSwitchBase](#mapswitchbase)).

All values below were read directly from the `_original.bin` files. Columns
marked *inferred* are interpretations of the label string, not values stored
in the file.

## File ID format

`<SWFL 8 hex digits><version 3 bytes>`, e.g. `00001A84 1D 28 01` = SWFL
`00001A84`, version `029.040.001` (each version byte read as decimal).

## Identifiers stored in the bin

| Item | Location | Format |
|---|---|---|
| Bootloader (SWFL + version) | `0x3FFD8F`, 7 bytes | `ID(4) ver(3)` |
| Software (SWFL + version) | `0x3FFD01`, 7 bytes | `ID(4) ver(3)`, equals the file ID |
| Calibration (ID + version) | `0x1FFD01`, 7 bytes | `ID(4) ver(3)` |
| Label string | ASCII, search for `#MEVD17` | `#<DME>#<C-sample>#DST#<variant label>#<cal ID string>#<build>` |

The same software version can ship with different calibration IDs, so
matching the SWFL alone does not identify a variant; compare the calibration
ID too.

## Index

| File ID | Engine | Chassis (*inferred*) | Gearbox (*inferred*) | Region (*inferred*) | DME | Software | Bootloader | Calibration | Label / build |
|---|---|---|---|---|---|---|---|---|---|
| `00001A841D1401` | **S55 B30** | F080 (M3/M4) | **HG (6MT)** | **US** | MEVD17.2.G | `00001A84` 029.020.001 | `00001A83` 010.059.002 | `0000260C` 029.020.242 | `6MC9ECCB` / `506_S55_BG2_US_242` |
| `00001A841D2801` | **S55 B30** | F080 (M3/M4) | **HG (6MT)** | **US** | MEVD17.2.G | `00001A84` 029.040.001 | `00001A83` 010.059.002 | `0000260C` 029.040.254 | `6MC9ED0B` / `510_S55_BG2_US_254` |
| `00005BA8134601` | **S55 B30** | F080 (M3/M4) | **HG (6MT)** | **US** | MEVD17.2.G | `00005BA8` 019.070.001 | `00005BA6` 011.019.001 | `00005ABE` 019.070.037 | `6MC9EEBB` / `530_S55_US_37_` |
| `00005BA8135001` | **S55 B30** | F080 (M3/M4) | **HG (6MT)** | **US** | MEVD17.2.G | `00005BA8` 019.080.001 | `00005BA6` 011.019.002 | `00005ABE` 019.080.042 | `6MC9EEEB` / `509_S55_US_42_` |
| `00005BA8135A01` | **S55 B30** | F080 (M3/M4) | **HG (6MT)** | **US** | MEVD17.2.G | `00005BA8` 019.090.001 | `00005BA6` 011.019.002 | `00005ABE` 019.090.044 | `6MC2EEGB` / `490_S55_US_44_` |

Notes:

- All bins in this folder contain the Bosch number `1037528872`.
- All S55 bins in this folder are labeled `HG-US`. There is no EU6 S55
  file and no DKG S55 file in this folder.
- Chassis, gearbox and region are read from the label string
  (`...-F080-HG-US`). Abbreviations that are not obvious (`BG2`) are left
  uninterpreted or marked as inferred.

## S55 code and calibration differences

Compared in 64 KiB blocks:

- Software `00001A84` 029.040.001 exists with more than one calibration (for
  example `0000260C` in `00001A841D2801`). Another image with the same software
  but a different calibration (a DKG EU6 S55, calibration `0000260B`) differs
  from `00001A841D2801` only in block 1 (`0x10000`) and blocks 24-29 and 31
  (`0x180000-0x1FFFFF`, calibration); executable code is identical. That image
  is not part of this folder.
- Different software version: `00001A841D1401` (029.020.001) vs
  `00001A841D2801` (029.040.001) differ in code (blocks 2-21, 23, 34-55) as
  well as calibration.
- `00005BA8` 019.070 vs 019.080 differ by a small amount (~37 KB, including
  code in blocks 2 and 34). 019.090 differs substantially from both.
- `00001A84` and `00005BA8` are different code bases.

## MapSwitchBase

For every ID the `_MapSwitchBase.bin` differs from `_original.bin` by about
42,000 bytes within one contiguous ~44 KB window inside the calibration area
(starting between `0x1CC93C` and `0x1DF0CC` depending on the file) and nowhere
else. The name suggests a base prepared for map switching; the purpose of the
rewritten block has not been confirmed.
