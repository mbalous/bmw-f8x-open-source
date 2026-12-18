# S55 Base vs CS DME: traced lookup paths and raw table layouts

Companion appendix to [S55_CS_comparison_research.md](S55_CS_comparison_research.md).
See the [main comparison report](S55_CS_comparison_research.md#at-a-glance) for
scope, image comparison, XDF-guided differences, and
[reproduction steps](S55_CS_comparison_research.md#reproduction).

## Contents

- [Traced lookup paths and runtime qualifications](#traced-lookup-paths-and-runtime-qualifications)
  - [Gate and fallbacks for four populated tables](#gate-and-fallbacks-for-four-populated-tables)
  - [Signed 6-by-6 and 20-by-16 paths](#signed-6-by-6-and-20-by-16-paths)
  - [Uniform 12-by-10 tables: filtered clamp-like path](#uniform-12-by-10-tables-filtered-clamp-like-path)
  - [Paired unsigned 6-by-6 tables](#paired-unsigned-6-by-6-tables)
- [Appendix: raw lookup-table layouts](#appendix-raw-lookup-table-layouts)

## Traced lookup paths and runtime qualifications

The following describes the unchanged instructions in these files, not a
measurement from the running ECU. Startup-like code at
`0x80116020–0x80116024` and `0x801160D2–0x801160D6` initializes `a0`
to `0xD0008E00`. If that value applies at the inspected calls, for example,
`[a0-0x17CC]` is `0xD0007634` and `[a0-0x11D4]` is `0xD0007C2C`.
The execution path, register state at each call and runtime mappings have
not been independently verified. The XDF suggests
names for some values at `0xC0000260`, `0xC00002D6`, `0xD000BBBC`, and
other runtime addresses, but their producers and physical units have not
been independently established.

### Gate and fallbacks for four populated tables

At the four call paths below, code reads a gate byte at `0x801B2F7C` (file
`0x1B2F7C`). It is `00` in **both** images. If a data read returns that
stored value, each inspected path skips its alternate table and uses the
listed fallback instead:

| Alternate header, file offset | Gate check, virtual address | Fallback header, file offset | Comparison |
|---|---|---|---|
| `0x1B399C` | `0x80282A6C–0x80282A7E` | `0x1B5AD0` | Fallback unchanged; CS alternate differs from CS fallback in 77 table bytes |
| `0x1B37B0` | `0x80282AF8–0x80282B02` | `0x1B57D0` | Fallback unchanged; CS alternate equals CS fallback |
| `0x1B39FE` | `0x802F5648–0x802F565A` | `0x1B5B32` | Fallback changes in 114 signed-byte cells; CS alternate differs from CS fallback in 25 table bytes |
| `0x1B3812` | `0x802F5784–0x802F5796` | `0x1B5832` | Fallback unchanged; CS alternate equals CS fallback |

The equality and byte counts cover each complete table, including dimensions
and axes: 98 bytes for each 6-by-6 table and 394 for each 20-by-16 table.
The changed `0x1B5B32` fallback has unchanged axes; for example, its cell at
file `0x1B5C1E` changes from `-4` to `-8`. Thus the stored gate does **not**
make all changes in these paths inactive: if the enclosing path runs and
the inputs reach affected cells, the fallback lookup can differ. Nor does
this establish that the alternates have no other consumers.

With a nonzero gate, the byte at `[a0+0x8D5]` also controls selection:
zero uses the fallback, bit 7 set uses the alternate directly, and otherwise
the two lookup results are blended. For fallback result `F`, alternate `A`,
and `flags = [a0+0x8D5]`, the inspected arithmetic is equivalent to
`F + trunc_toward_zero((A - F) * ((flags & 0x7F) << 1) / 256)`.
The signed correction before the arithmetic shift matters for negative
products. See `0x80282AA2–0x80282AD4` and
`0x802F567E–0x802F56BA`.

The diagram applies only to the **four inspected paths** above. It does not
describe every use of the gate or establish that a path is executed.

```mermaid
flowchart TD
    Start["Inspected lookup path reached"] --> Gate{"Gate 0x801B2F7C is zero?"}
    Gate -- Yes --> Fallback["Look up fallback"]
    Gate -- No --> Flags{"Flags at a0 + 0x8D5"}
    Flags -- Zero --> Fallback
    Flags -- Bit 7 set --> Alternate["Look up alternate"]
    Flags -- Otherwise --> Blend["Look up both and blend"]
    Fallback --> Selected["Selected lookup result"]
    Alternate --> Selected
    Blend --> Selected
```

The gate conclusion assumes the program actually reads the stored flash
byte. The TC1797 datasheet, section 2.3.7
([Infineon PDF](https://www.infineon.com/assets/row/public/documents/10/49/infineon-tc1797-datasheet-en.pdf);
[readable page](https://www.qdatasheet.com/pdf-html/887630/Infineon/34page/SAK-TC1797-512F180EF.html))
describes data-access overlays that can redirect program-memory calibration
reads at runtime. It does not show whether an overlay is configured on this
ECU or covers this address. The enclosing routines also have their own
conditions; static bytes alone do not prove which paths execute.

### Signed 6-by-6 and 20-by-16 paths

- The two signed 6-by-6 lookups take signed halfwords from `0xC00002D6`
  and `0xD000BBBC`. Their selected results are stored at `[a0-0xEC0]`
  for `0x1B399C`/`0x1B5AD0`, and `[a0-0xEBE]` for
  `0x1B37B0`/`0x1B57D0` (`0x80282A84–0x80282AF6` and
  `0x80282B08–0x80282B7A`).
- The 20-by-16 lookups use signed halfwords from `0xC0000260` and
  `[a0-0xEDE + 2*d10]`. Their selected signed-byte results are stored at
  `[a0+0x942 + d10]` and `[a0+0x945 + d10]`, respectively. Subsequent
  code multiplies each result by a signed halfword from
  `[a0-0xEC0 + 2*d10]` or `[a0-0xEBE + 2*d10]`, divides by `2^14`
  with truncation toward zero, and saturates to signed 8 bits
  (`0x802F56E2–0x802F5746`, `0x802F581E–0x802F5882`). Another lookup
  result is then added and saturated to signed 8 bits, stored at
  `[a0+0x91A + d10]` or `[a0+0x91B + d10]`.
- At index `d10 = 0`, these halfword addresses match the two 6-by-6 output
  addresses above. This is an address-level connection, not proof of
  scheduling, freshness, or corresponding producers at other indices.
  The `/2^14` operation is a fixed-point arithmetic fact, not an identified
  physical conversion.

### Uniform 12-by-10 tables: filtered clamp-like path

At `0x802FD244–0x802FD264`, bit 0 of a dynamic byte, extracted into `d10`
at `0x802FD0C2–0x802FD0C4`, enables the lookup. Bit 1 of that byte,
extracted into `d6`, selects `0x1A7BEE` when set and `0x1A7D02` when
clear. The first lookup argument is `d11`; the second is an unsigned byte
from `[a0-0x1B0]`. Both selected tables have uniform cells, so their changed
raw result is 5,500 versus 6,500 regardless of axis position, assuming the
lookup runs normally.

Earlier in the surrounding routine, `0x802FC462–0x802FC470` loads `d11`
from `[a0-0x1046]` if the byte at file `0x1A872B` is 1, or from
`[a0-0x1234]` otherwise. That byte is zero in both images. Linear
disassembly shows no intervening explicit `d11` assignment before the lookup,
but a complete control-flow and interprocedural proof was not performed, so
this is **candidate input provenance**, not a confirmed signal identity.
The producer of the dynamic enable/selection byte is also unresolved.

The selected result is passed to the stateful helper `0x80289E60` with a
coefficient and 32-bit state at `[a0-0x3320]`. The helper subtracts the
signed high-word-scale state from the target, applies a saturating
multiply-add, stores the updated state, and returns it divided by `2^16`
with signed truncation toward zero. At `0x802FD2AE–0x802FD2B4` a condition
can initialize that state before the call. The caller adds the signed
halfword `[a0-0x10EE]` and saturates to signed 16 bits, storing the result
at `[a0-0x17DC]`. When enabled, it then takes the signed minimum with
`[a0-0x17D6]` and stores it at `[a0-0x17DE]`
(`0x802FD2B8–0x802FD302`); when disabled, it uses `[a0-0x17D6]` instead.
This is evidence of a filtered, limit/clamp-like path, not proof of an RPM
limit or any other named physical function.

```mermaid
flowchart LR
    Inputs["Lookup inputs<br/>d11 and a0 - 0x1B0"] --> Enable{"d10 enabled?"}
    Enable -- Yes --> Lookup["Select 12 x 10 table<br/>using d6"]
    Lookup --> Filter["Stateful filter<br/>0x80289E60"]
    Filter --> Offset["Add offset and<br/>saturate to signed 16-bit"]
    Offset --> Minimum["Signed minimum"]
    Other["Other value<br/>a0 - 0x17D6"] --> Minimum
    Minimum --> Output["Store at a0 - 0x17DE"]
    Enable -- "No: use a0 - 0x17D6" --> Output
```

### Paired unsigned 6-by-6 tables

The `0x1A7E16` table has a second changed peer at `0x1A7F6E`. Its axes
match the first table, including the last first-axis breakpoint change
from `7600` to `8000`. Its Base cells are also all `65535`; CS cells
are six consecutive groups of six values:
`53747, 46039, 43830, 42402, 41690, 40473`.

At `0x802FC5FE–0x802FC632`, the two lookups are called in sequence
with the signed halfword at `0xC0000260` and the low 16 bits of the
halfword at `0xD000B906`, zero-extended. At `0x802FC636–0x802FC65C`,
bit 7 of `[a0+0x8D5]` selects the second result directly; otherwise,
the code blends first toward second using the low-seven-bit formula above.
At `0x802FC6B0–0x802FC6C8`, it multiplies the blended unsigned value by
another unsigned lookup result, shifts the product right logically by 15,
applies unsigned-16 saturation, and stores `[a0-0x17BE]`. This is a
Q15-like arithmetic factor, not a verified physical scale; `0xFFFF` is
not proven to be a sentinel.

<details>
<summary>Raw lookup layouts and detailed numerical reproduction</summary>

## Appendix: raw lookup-table layouts

The two-dimensional lookup routines read two one-byte dimension fields,
followed by axes and cells. Inspected paths use `ld.h` for signed 16-bit
cells, `ld.hu` for unsigned 16-bit cells, and `ld.b` for signed 8-bit
cells. Multibyte values are little-endian. Storage-order groups shown below
are not assigned physical axis names.

### Two 12-by-10 tables: all cells 5,500 to 6,500

| Header/file offset | Cell range | Base cells | CS cells |
|---|---|---|---|
| `0x1A7BEE` | `0x1A7C12–0x1A7D01` | 120 x 5,500 | 120 x 6,500 |
| `0x1A7D02` | `0x1A7D26–0x1A7E15` | 120 x 5,500 | 120 x 6,500 |

Both tables have identical, unchanged axes:

- First axis, 12 signed 16-bit values: `1000, 2500, 3000, 4000, 4500, 5000,
  5250, 5400, 6000, 6500, 7000, 7500`.
- Second axis, 10 unsigned bytes: `0, 1, 2, 3, 4, 5, 6, 7, 8, 9`.

The raw cell increase is 1,000 (about 18.18%). The XDF labels the axes RPM
and gear, and labels the cells modeled torque limits with a `0.1 Nm` scale;
see the [XDF-guided analysis](S55_CS_comparison_research.md#modeled-torque-and-dct-labeled-ceilings).
These are not independently verified signal names or units.

At virtual addresses `0x802FD248–0x802FD264`, unchanged program code selects
`0x801A7BEE` or `0x801A7D02` according to `d6`, then calls lookup routine
`0x802870F2`. The lookup is conditional on the surrounding control flow. The
routine reads the dimensions and axes and branches to interpolation code at
`0x80287B30`, which loads signed 16-bit cells. This establishes that these
are code-referenced lookup tables, not merely repeating byte patterns.

### A 6-by-6 unsigned table: formerly all `0xFFFF`

Header: `0x1A7E16`; cells: `0x1A7E30–0x1A7E77`.

| Item | Base | CS |
|---|---|---|
| First axis | `4000, 5500, 6000, 6500, 7000, 7600` | `4000, 5500, 6000, 6500, 7000, 8000` |
| Second axis | `0, 100, 200, 300, 400, 600` | unchanged |
| 36 cells | all `65535` (`0xFFFF`) | six consecutive groups of six values, below |

CS cells in storage order, with each value repeated six times:
`53747, 45386, 43256, 41658, 40542, 39109`.

The code at `0x802FC5B4–0x802FC5BA` constructs `0x801A7E16` and passes it to
`0x80286DF2` at `0x802FC620`; its cell interpolation path uses `ld.hu` at
`0x80287C60`. Thus the values are unsigned in this lookup. Whether `0xFFFF`
acts as a sentinel, a maximum, or something else is unknown.

### Two 6-by-6 signed tables: zero cells replaced

The headers are `0x1B37B0` and `0x1B399C`. Their signed 16-bit cell ranges
are `0x1B37CA–0x1B3811` and `0x1B39B6–0x1B39FD`. In each table, all 36
Base cells are zero; 35 of the 36 CS cells are nonzero.

| Axis | Base, both tables | CS `0x1B37B0` | CS `0x1B399C` |
|---|---|---|---|
| First, signed 16-bit | `100, 300, 500, 700, 900, 1050` | `2000, 8000, 9000, 10000, 11000, 12000` | same as other CS table |
| Second, signed 16-bit | `-200, 0, 100, 200, 300, 400` | `200, 400, 500, 600, 700, 900` | `200, 300, 350, 400, 500, 700` |

CS cells at `0x1B37CA`, six consecutive groups of six:

```text
 -4946  -2967  -1125   1319   4269   8622
     0   5632   8594  12214  16148  24232
   548   6112   9186  12858  16850  25147
  1052   6678   9817  13533  17524  25990
  1577   7350  10377  14445  18468  26940
  2205   8111  11443  15677  19574  28133
```

CS cells at `0x1B39B6`, six consecutive groups of six:

```text
 -3470  -2639  -1063    782   3381   6924
     0    876   2710   5082  10953  21361
   384   1684   3597   5986  11771  22082
   888   2414   4521   6913  12698  23178
  1413   3250   5542   7898  13709  24068
  2041   3847   6222   8612  14715  24862
```

Code at `0x80282B08–0x80282B1A` passes `0x801B37B0` to
`0x802873F2`; code at `0x80282A84–0x80282A96` similarly passes
`0x801B399C`. The helper calls `0x80288DE6` for both axes, which uses
signed halfword loads, and then the signed-cell interpolation code at
`0x80287B30`. Both call paths are conditional; populated tables alone do not
prove that a particular operating condition uses them.

### Two 20-by-16 signed-byte tables: zero-filled to populated

| Header | Cell range | Base | CS |
|---|---|---|---|
| `0x1B3812` | `0x1B385C–0x1B399B` | 320 zero cells | 277 nonzero; range `-30` to `0` |
| `0x1B39FE` | `0x1B3A48–0x1B3B87` | 320 zero cells | 285 nonzero; range `-30` to `0` |

Both Base tables have zero-filled axes; both CS tables have the same axes:

- First axis, 20 signed 16-bit values: `650, 750, 1000, 1250, 1500, 1750,
  2000, 2250, 2500, 2750, 3000, 3250, 3500, 4000, 4500, 5000, 5500, 6000,
  7000, 7500`.
- Second axis, 16 signed 16-bit values: `2000, 4000, 6000, 7500, 9000,
  10000, 11000, 12000, 13000, 14000, 15000, 16000, 17000, 18000, 19000,
  20000`.

For both CS tables, the first 16 stored signed bytes are:
`0, -26, -30, -18, -18, -18, -18, -18, -18, -18, -18, -18, -18, -18, -18, -18`.
The code at `0x802F579C–0x802F57B2` and `0x802F5660–0x802F5676`
passes the respective structures to `0x80287692`, whose interpolation path
uses signed byte loads at `0x80287CEE`. The negative raw values are not proof
of a negative physical quantity: conversion and units are unknown.

### A 12-by-12 table: XDF-labeled integral factor

At `0x1AF8A4`, both images contain dimension bytes `12, 12`, followed by
two plausible 16-bit axes and 144 16-bit cells at
`0x1AF8D6–0x1AF9F5`. The first axis is unchanged:
`800, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 5500, 6500`.
Interpreting the second axis as signed, its last two values change from
`1600, 2400` to `2400, 4800`; the other ten values are unchanged. Of the 144
candidate cells, 93 change. The first 36 remain zero in both images.

The XDF calls this `KF_FATLR_I`, a wastegate control integral factor, and
uses unsigned 16-bit cells scaled by `1/65536`. At
`0x802ECE82–0x802ECE96`, code passes the header to `0x80286D32`, whose
interpolation path uses unsigned halfword cell loads. See the
[XDF interpretation and downstream state update](S55_CS_comparison_research.md#wastegate-integral-factor-candidate-and-its-state).

