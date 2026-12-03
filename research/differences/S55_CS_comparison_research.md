# S55 Base vs CS DME: calibration research

## Contents

- [Sport torque-map follow-up](../driver-modes/S55_sport_torque_map_research.md)
- [Turbo, compressor and ignition comparison charts](S55_base_cs_visual_comparison.md)
- [At a glance](#at-a-glance)
- [Scope and confidence](#scope-and-confidence)
- [Image comparison](#image-comparison)
- [Cross-check against a public XDF](#cross-check-against-a-public-xdf)
- [Memory map](#memory-map)
- [XDF-guided differences](#xdf-guided-differences)
- [Normal, Sport and Sport+](#normal-sport-and-sport)
- [Traced lookup paths and runtime qualifications](#traced-lookup-paths-and-runtime-qualifications)
- [Appendix: raw lookup-table layouts](#appendix-raw-lookup-table-layouts)
- [Reproduction](#reproduction) and [open questions](#open-questions)

## At a glance

The two 4 MiB images differ in **8,393 bytes**, all within file offsets
`0x180000–0x1FFFFF`. The inspected lookup code is identical; this does not
prove that every byte in the changed region is calibration or establish
official BMW SWFK/SWFL assignments.

The table below uses names and scales from the third-party XDF. They are
**interpretations of calibration values**, not measured vehicle behavior.

| Area | Base → CS finding | Details |
|---|---|---|
| Modeled torque limits | Two uniform tables: `550 → 650 Nm` | [Torque](#modeled-torque-and-dct-labeled-ceilings) |
| DCT-labeled ceiling | At `5,000 rpm`: `550 → 612 Nm` | [Torque](#modeled-torque-and-dct-labeled-ceilings) |
| Load ceiling | All 80 cells increase; scaled ranges `135–195 → 180–220` | [Load](#load-ceiling-like-table) |
| Load-curve selector | Stored selector changes `1 → 0`; neither value selects the two changed uniform curves in the inspected path | [Selector](#load-curves-and-their-selector) |
| Turbo control | Integral, proportional and derivative candidates change; their lookups have conditional paths | [Integral](#wastegate-integral-factor-candidate-and-its-state), [P/D](#proportional-and-derivative-candidates) |
| Compressor characteristic | Axis shifts; 280 of 300 cells at shared breakpoints remain equal | [Compressor](#compressor-characteristic-table-changed-axis-matters) |
| Ignition | Main, protection, optimum, minimum-angle and efficiency-related candidates change | [Ignition](#ignition-related-tables-and-the-gate) |
| Coolant target | At an XDF-scaled input of `32`, the high curve gives `95 → 85` | [Cooling](#coolant-target-curves) |

Some alternate tables are bypassed when the stored zero gate is read, but
one selected fallback changes, and a separate protection map is looked up
before that gate is checked. Neither the active ECU state nor the resulting
torque, power, boost, ignition timing, or coolant temperature is established.

## Scope and confidence

This is a read-only reverse-engineering investigation of `Base.bin` and
`CS.bin`. File offsets are hexadecimal and inclusive unless stated otherwise.
Numbers are **raw values** unless explicitly attributed to an external XDF.
XDF names and units are useful hypotheses, not official or independently
verified definitions. Operating conditions and effects on the engine remain
unresolved. This is not a complete interpretation of all 1,427 changed ranges.

The complete byte comparison is in [Base_vs_CS.radiff.txt](Base_vs_CS.radiff.txt):
each line gives the Base offset and bytes, then the CS bytes and offset.

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| Binary comparison | Which bytes and raw table cells differ | Runtime use or physical effect |
| Radare2 and Ghidra TriCore analysis | The inspected lookup, selection and arithmetic paths | ECU scheduling, live inputs or overlays |
| Third-party XDF | Candidate names, units and conversions | Authoritative definitions for this ECU |
| ECU or packaging metadata | Not independently obtained for this investigation | The complete live memory map or active calibration |

Ghidra 12.2 was also used through its MCP with the
`tricore:LE:32:default` language. The reusable local project is
`ghidra/S55_Ghidra.gpr`, with its required sibling
`ghidra/S55_Ghidra.rep` directory. Both images reopen at the working base below
with 5,542 discovered functions each. Ghidra reports no analysis currently
running, but does not mark either raw image as fully analyzed. The project
is a reusable starting point, not a fully recovered source-level
decompilation.
Selected decompilation findings were checked against instructions.
Ghidra's output is not treated as authoritative for TriCore saturating
arithmetic or signed division.

## Image comparison

| Property | Base | CS |
|---|---|---|
| Size | 4,194,304 bytes | 4,194,304 bytes |
| SHA-256 | `c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2` | `18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89` |
| Embedded variant identifier | `510_S55_BG2_EU6_DKG_254` | `510_S55_CSL_EU6_DKG_254` |
| Shared identifier | `6MC9ED0B` | `6MC9ED0B` |

There are **8,393 differing bytes** (0.2001%) in 1,427 contiguous ranges.
Every difference is in `0x180000–0x1FFFFF`; the first and last differing
offsets are `0x181BF4` and `0x1FFEFF`. Everything outside this interval is
byte-identical. The region has a `DST` marker near its end; the unchanged
region ending at `0x3FFFFF` has a `PST` marker. This supports a data-versus-
program distinction, but the raw image alone does not establish the official
BMW SWFK/SWFL assignment.

Changed bytes by 64 KiB file block:

| Block | Changed bytes |
|---|---:|
| `0x180000–0x18FFFF` | 1,566 |
| `0x190000–0x19FFFF` | 464 |
| `0x1A0000–0x1AFFFF` | 3,443 |
| `0x1B0000–0x1BFFFF` | 2,565 |
| `0x1C0000–0x1CFFFF` | 70 |
| `0x1D0000–0x1DFFFF` | 138 |
| `0x1F0000–0x1FFFFF` | 147 |

Some differences are identifiers or opaque metadata, not map cells. For
example, `BG2` becomes `CSL` at `0x1D2C92`, `0x1FFDC0`, and `0x1FFE12`.
Bytes at `0x1FFD0D–0x1FFD8B` also differ; their purpose has not been verified.

## Cross-check against a public XDF

The public [BMW-XDFs definition `00001A841D2801.xdf`](https://github.com/dmacpro91/BMW-XDFs/blob/54af7a610fc9df0270f4796feb16eceae36a9003/F%20series%20N55%20S55%20N13/00001A841D2801.xdf)
and its [paired original binary](https://github.com/dmacpro91/BMW-XDFs/blob/54af7a610fc9df0270f4796feb16eceae36a9003/F%20series%20N55%20S55%20N13/00001A841D2801_original.bin)
are especially useful comparison material. The XDF is a third-party tuning
definition, not an official BMW A2L/DAMOS. Its labels can be wrong or
inconsistent; the findings below distinguish its claims from code evidence.
The links pin repository commit `54af7a610fc9df0270f4796feb16eceae36a9003`.

The analyzed XDF SHA-256 is
`b613f6ab706d25887e0a39b8deb047b1a8343a0c0e9cd96f672cdf716eac3560`;
the paired original's is
`54833b9029b46fdccb0985aef7d55166635510c63e00567f672db1fc80f99786`.
The original is 4 MiB and contains `10SW018905` and `6MC9ED0B`, as does
Base. It is **not** identical to Base: 44,321 bytes differ in
`0x000000–0x01FFFF`, and 6,333 differ in `0x180000–0x1FFFFF`. All bytes
from `0x020000–0x3FFFFF` outside that calibration interval match Base.
The primary structures checked in the earlier comparison, including their
axes and cells, match between the public original and Base. The additional
ignition and mode candidates below have not all been checked against that
reference. This match does not hold for every XDF entry: for example, five
bytes of the XDF-only driver request table at `0x1BA01E` differ between the
reference and Base. These facts support using the definitions as leads, but
do not validate them.

A mechanical cross-check of contiguous 8-, 16-, and 32-bit XDF table `z`
data spans with zero declared strides finds 4,959 of the 8,393 changed
Base/CS bytes in at least one such span. This includes autogenerated axis
entries and overlapping or duplicate definitions; it does not establish that
all those bytes have correct names, that the remaining bytes are unimportant,
or that any map is active. Flags and noncontiguous entries were not counted.

## Memory map

The raw image has no standard executable header. For this investigation it was
mapped at **`0x80000000 + file offset`**. Both files contain the following
little-endian header fields: a pointer at header offset `+0x08` and start/end
words at `+0x38/+0x3C`. The pointer chain and ranges agree with this mapping:

| Header file offset | Next header pointer | Declared range, inclusive |
|---|---|---|
| `0x000000` | `0x80020000` | `0x80000000–0x8000FBFF` |
| `0x020000` | `0x80220000` | `0x80020000–0x8017FBFF` |
| `0x220000` | `0x80180000` | `0x80220000–0x803FFBFF` |
| `0x180000` | `0x00000000` | `0x80180000–0x801FFBFF` |

The embedded pointers form this chain; the order shown is **not** file order:

```mermaid
flowchart LR
    H0["File 0x000000<br/>VA 0x80000000"] --> H1["File 0x020000<br/>VA 0x80020000"]
    H1 --> H2["File 0x220000<br/>VA 0x80220000"]
    H2 --> H3["File 0x180000<br/>VA 0x80180000"]
    H3 --> END["Null pointer"]
```

These are **embedded image metadata**, not independently obtained BMW
packaging metadata or a live ECU memory-map read. Their range endings do not
describe every byte of the file. TriCore code also constructs addresses of
the structures below and passes them to lookup routines. A public
[TC1797 linker memory description](https://raw.githubusercontent.com/open-vela/prebuilts_gcc_linux_tricore/refs/heads/dev/lib/gcc/tricore-elf/11.3.1/memory-tc1797.x)
lists internal flash starting at `0x80000000`, supporting that base. It lists
its second bank at `0xA0200000`; this alone does not establish that the
image's `0x80200000` region is the same bank or prove an address alias.
The TC1797 identity was supplied by the user, not verified from this ECU.
The working image mapping is therefore well supported but the complete
physical and runtime ECU map remains unverified.

## XDF-guided differences

All physical values and named functions in this section are **XDF
interpretations**, supported where noted by matching addresses, layouts and
code, rather than independently confirmed ECU measurements.

### Modeled torque and DCT-labeled ceilings

For `0x1A7BEE` and `0x1A7D02`, the XDF calls the tables
`KF_MDKMAX_GANG_MOD2` and `KF_MDKMAX_GANG_MOD1`, respectively, with a
`0.1 Nm` cell scale and RPM/gear axes. Under that interpretation, both
uniform tables change from **550 to 650 Nm**. The previously traced
stateful filter and signed minimum are consistent with a limit-like role;
the XDF does not prove actual delivered engine or wheel torque.

Another lookup at header `0x1A84A4`, cells `0x1A84D2`, is labeled
`KL_MDKMX_ATL_DKG` / “Torque request ceiling (DCT)”. Its XDF scale is
`0.1 Nm` and its axis is RPM. Both axes and cells change, so comparing the
same array index would be misleading. At shared breakpoints:

| XDF RPM | Base, XDF Nm | CS, XDF Nm |
|---:|---:|---:|
| 300 | 550 | 600 |
| 4,000 | 550 | 605 |
| 5,000 | 550 | 612 |
| 6,000 | 505 | 537.9 |
| 7,000 | 433 | 452 |
| 7,500 | 385 | 395 |

At `0x802FCDF2–0x802FCE16`, a dynamic condition controls this lookup;
the code also looks up the curve at `0x1A7FD0`, labeled WMI in the XDF,
and subsequent conditions select or blend results. The labels alone do not
establish which branch runs, that water injection is installed, or that
these numbers are measured torque.

### Load-ceiling-like table

Header `0x1887B6`, cells `0x1887DC–0x18887B`, is called
`KF_RFMAXATL_KR` / “Load ceiling (main)” by the XDF. Its 10-by-8 axes
are unchanged. All 80 unsigned raw cells increase: Base range
`13500–19500`, CS range `18000–22000`; the per-cell increases are
`500–4500`. The XDF uses `X*0.01`, giving ranges `135–195` and `180–220`,
but does not specify a cell unit.

At `0x802FC834–0x802FC846`, code supplies `d11` and a stack-held input to
the table, then blends its result with another lookup and applies a signed
minimum at `0x802FC84A–0x802FC872`. The helper reads signed cells, whereas
the XDF marks these cells unsigned; all actual cells here are below `32768`,
so the interpretations coincide for these images. This supports a
limit-like role, not a confirmed boost-pressure or power increase.

### Load curves and their selector

The XDF labels curves at headers `0x196DC6` and `0x196FDA` “Max load
(spool)” and “Max load (main)”. Both have unchanged axes and uniform
cells: `19600` in Base and `25000` in CS. The XDF scales the cells by
`1/100` but specifies no cell unit.

At `0x802AE8FA–0x802AEA7A`, code reads the selector at `0x80197067`
(file `0x197067`):

| Stored selector | Path in this code |
|---|---|
| `1` (Base) | Read the signed halfword at file `0x183E72`, raw `19500` in Base |
| `2` | Read `[a0-0x17CC]` |
| `3` | Use a separate stateful calculation |
| `4` | Look up and blend the two changed curves |
| Other, including `0` (CS) | Read `[a0-0x17CC]` |

Consequently, if these flash values are read, **neither image selects
the two changed curves in this particular path**. The signed constant at
`0x183E72` also changes to `21500` in CS, but the CS selector does not
select that constant in this path. This does not exclude other consumers
or runtime overlays.

Ghidra identifies this code inside the routine at `0x802AE686`.
Its enclosing check at `0x802AE6D6–0x802AE6EC` bypasses the selector
when the byte at `0x80197060` is nonzero, instead using the signed
constant at `0x80183E76`. The stored byte is zero in both images;
the constant is `100` in both. Ghidra also identifies a call to this
routine at `0x8029EB64`, but this does not establish when it runs.

At `0x802AEA7C–0x802AEA94`, the selected value is used as the upper
operand of a signed minimum. A candidate producer for the CS fallback
is at `0x802FCAFA–0x802FCB1A`: it stores the minimum of `d10`, the
signed halfword at `0xC000072C`, and a lookup of the unchanged
12-by-16 structure at `0x1A802A` into `[a0-0x17CC]`. This is a
shared-address connection, not proof of scheduling or freshness.

### Wastegate integral-factor candidate and its state

For `0x1AF8A4`, the XDF identifies the first axis as RPM, the signed second
axis as pressure difference in hPa (`raw/8`), and the unsigned cells as
`raw/65536`. Its last two pressure-axis breakpoints change from
`200, 300` to `300, 600` hPa; 93 of 144 cell values change. The raw
cell range changes from `0–11470` to `0–4882` (approximately
`0–0.1750` to `0–0.0745` with the XDF scale). These are table ranges,
not observed controller output.

At `0x802ECE68–0x802ECE96`, a nonzero byte at `0x801B0924` selects a
constant instead of the table; the stored byte is zero in both images.
On the table path the result is multiplied by `[a0+0x601]` and saturated
to unsigned 16 bits. At `0x802ECECE–0x802ECF0A`, another zero stored
selector, `0x801B092B`, permits a call to `0x80289E38`. That helper
uses a signed saturating multiply-add into the 32-bit state
`[a0-0x3134]`, clamps the state between shifted bounds, stores it, and
returns a high-word-scale result. The increment is zeroed in one dynamic
condition; other preceding conditions can reset the state. This is
consistent with an integral-control path but does not establish its complete
enable logic or calibrated engineering units. As with the earlier gate,
runtime overlays and the surrounding control flow remain unverified.

### Proportional and derivative candidates

The XDF labels header `0x1AF1DC` / cells `0x1AF202` as
`KF_PDIFF_ATLR_P` (“WGDC P-Factor”). Its first axis is signed pressure
difference, `raw/8` hPa; its second is unsigned flow,
`raw/32/3.6` g/s; its signed cells use `raw/16` hPa. Both axes change.
Of 55 cells at common axis knots, 32 change; for example, at raw
axis values `400` and `22400`, the cell changes `1120 → 1520`
(`70 → 95` under the XDF cell scale).

The XDF labels header `0x1AF292` / cells `0x1AF2CC` as
`KF_PATLR_D` (“WGDC D-Factor”), with both signed axes scaled `raw/8`
and cells scaled `raw/512`. The axes are unchanged and 51 of 196
signed cells change. At the shared raw axis values `3200` and `216`,
the cell changes `1383 → 10240` (approximately `2.70 → 20` under
the XDF cell scale).

At `0x802EC2DE–0x802EC33C`, code looks up both tables using the
signed halfword `[a0-0x11D4]` as their first input. The second inputs
are `[a0-0x1188]` unsigned for the P candidate and `[a0-0x11D8]`
signed for the D candidate. The lookup helpers use signed cells.
The P result is multiplied by another unsigned intermediate, divided
by `2^15` with signed truncation, and saturated; the D result is
multiplied by a further curve result, divided by `2^12` with signed
truncation, and saturated. These are arithmetic observations, not
independently verified physical conversions or final actuator commands.

This sequence is inside the branch beginning at `0x802EC20C`.
The preceding branch at `0x802EC1D8–0x802EC208` takes another lookup
instead when the byte at `0x801B0928` is nonzero. Its stored value
is zero in both images, but an enclosing dynamic mask and possible
overlays still qualify execution.

### Compressor-characteristic table: changed axis matters

The XDF names header `0x1AFA84`, cells `0x1AFACE–0x1AFD4D`,
`KF_ATL_PVERD`, a 20-by-16 compressor/turbine-power characteristic. It
assigns the first axis `raw/8192`, the second `raw/32/3.6` g/s, and
cells `raw/1024` kW. The first axis is unchanged. The second loses raw
breakpoint `0`, shifts its next 15 breakpoints left, and adds `55360`
at the high end. Under the XDF conversion, the added breakpoint is
approximately `480.56 g/s`; the preceding shared maximum `51008` is
approximately `442.78 g/s`.

Although 301 of 320 cells differ at the same storage indices, aligning
the 15 common flow breakpoints instead reveals **280 of 300 common
breakpoint cells unchanged**. The other 20 are all at raw flow `51008`,
one for each first-axis row, and increase by approximately 5%. For example,
the first row changes from raw `13429` to `14100` at that same flow
breakpoint. The new highest-flow column has no Base counterpart. This
distinguishes real changes at shared knots from apparent changes caused
by the shifted axis; it does not establish behavior between knots or
outside the axis range.

At `0x802EC220–0x802EC248`, code calls `0x80287752` with unsigned
halfwords from `[a0-0x11E2]` and `[a0-0x11F2]`; that helper searches
unsigned axes and interpolates unsigned cells. A subsequent conditional
division and saturation at `0x802EC250–0x802EC27C` means the table output
is not necessarily the final downstream quantity.

### Ignition-related tables and the gate

The XDF identifies the changed fallback at `0x1B5B32` as
`KF_DZWT_PF1`, a temperature correction to the knock-limit ignition
angle, with signed-byte cells scaled by `0.5°`. For example, the changed
cell at `0x1B5C1E` is `-4` to `-8` raw, or `-2°` to `-4°` under that
definition. Its axes are unchanged and are labeled RPM and percent.
The corresponding unchanged fallback `0x1B5AD0` is labeled
`KF_FDZWT_PF1`, a temperature correction factor, scaled approximately
`1/16384`; this is consistent with the downstream `/2^14` multiply
already observed. Signal names and final ignition effect remain unverified.

The XDF also calls header `0x1B541C` / cells `0x1B546E`
`KF_ZW_PF1` (“Timing (main)”), with signed-byte cells at `0.5°`.
Its axes are unchanged and 108 of 400 cells differ. At the XDF's
`3500 RPM` and `60%` axis entries, for example, the cell changes
from raw `70` to `68`, or `35°` to `34°`. The selector chain below
shows how this changed map can contribute to an intermediate result;
dynamic selector values are not resolved.

The path at `0x802F5130–0x802F52FA` runs when either of two lookups
using header `0x1B63FC` returns `1`. It uses signed halfwords from
`0xC0000260` and `[a0-0xEE8 + 2*d10]` as map inputs. Let `P` be the
unsigned runtime byte `[a0+0x5F1]`, `S` be `[a0+0x8A8]`, and `T`
be `[a0+0x89E]`:

- If `P != 0`, look up header `0x1B55FE` and store it at
  `[a0-0xEBC+d10]`. If `P != 255`, also look up the main path:
  `S=0` selects `0x1B541C`, `S=255` selects `0x1B4C8A`, and
  intermediate `S` blends from the main lookup toward the latter using
  `main + trunc_toward_zero((other-main)*S/256)`.
- Still for `P != 255`, `T=0` retains that result, `T=255` selects
  header `0x1B523A`, and intermediate `T` blends toward it with the
  same signed-truncation rule. The result is stored at
  `[a0-0xECC+d10]`.
- `P=0` uses `[a0-0xECC+d10]`, `P=255` uses `[a0-0xEBC+d10]`,
  and intermediate `P` blends between them. The code adds signed byte
  `[a0+0x910]`, saturates to signed byte, and stores the result at
  `[a0-0xECA+d10]`.

The three alternate tables named above are unchanged between these images.
The branch endpoints select the alternate directly; `255` is not merely
an ordinary `255/256` blend. These observations do not establish the
runtime selectors, the provenance of the inputs or the final spark angle.

Header `0x1B3E76` / cells `0x1B3EB4` is labeled
`KF_ZW_BEST_BS_PF1` (“Timing component protection 1”), also at `0.5°`.
All 200 Base cells are raw `120`; 140 CS cells change and the CS range is
`8–120`. Its load-labeled axis also changes, so same-index comparisons
do not generally compare the same operating point. At
`0x802F5EA4–0x802F5ECE`, the table is looked up and stored when the
enclosing condition holds. The familiar gate at `0x801B2F7C` is checked
**after** that lookup, at `0x802F5ED0–0x802F5EE4`: a nonzero gate adds a
separate signed-byte offset, while zero skips that addition. Thus the
stored zero gate does not, by itself, bypass this changed protection map.
At the shared XDF-labeled `500 RPM`, `170%` knot, Base raw `120`
becomes CS raw `16` (`60° → 8°` under the XDF definition). Only 3 of
the 10 load knots are shared, giving 60 common-knot cells, of which
20 change. The analogous table `0x1B3D70` is unchanged and is looked up
under its own condition at `0x802F5EF4–0x802F5F34`; it too is looked up
before the gate-dependent offset. Their exact roles and effective final
timing are not established.

### Optimum and correction-factor candidates

The XDF labels `0x1B7606` / cells `0x1B7650` `KF_ZWOPT_PF1`,
“Timing (optimum)”. Its 20-by-16 signed-byte cells use `0.5°` per raw
unit, its axes are unchanged, and 21 cells change. At the shared
`3500 RPM`, `170%` knot, raw `29 → 26` (`14.5° → 13°`). At
`0x802F6ABE–0x802F6B22`, selector `[a0+0x8A8]` chooses or blends this
table with unchanged header `0x1B7790` using the same zero/255 endpoint
and intermediate `/256` rule as the main-map selector. The inputs are
signed halfwords `0xC0000260` and `[a0-0xEE4 + 2*d9]`. This section
is skipped when the byte at `0xD000C214` is `255`.

If either of the subsequent selector lookups equals `1`, code also
selects or blends that result with unchanged `0x1B747C` using
`[a0+0x89E]`, looks up changed header `0x1B77F2`, and selects or blends
between those results using `[a0+0x5F1]`
(`0x802F6B22–0x802F6C2C`). The XDF calls `0x1B77F2` /
`0x1B7814` `KF_ZWOPT_VKOAD_PF1`, “Timing 1 carbon deposit”:
one of 64 cells changes, at the common `2500 RPM`, `190%` knot,
raw `25 → 26` (`12.5° → 13°`). At `0x802F6C2C–0x802F6C50`
the separate offset is added only if the gate is exactly `1`; the
stored gate is `0` in both files.

Two additional XDF-labeled factors have changed RPM axes:

| XDF label | Header / cells | Same-index changed cells | Example at common XDF-labeled knot |
|---|---|---:|---|
| `KF_FZWO_TANKOR` | `0x1B7854` / `0x1B786E` | 11 / 36 | `1000 RPM`, `150%`: raw `16384 → 4096`, approximately `1 → 0.25` |
| `KF_FZWO_LAMKOR` | `0x1B78B6` / `0x1B78C8` | 6 / 16 | `3000 RPM`, `15%`: raw `16384 → 0`, approximately `1 → 0` |

Both use signed 16-bit cells with XDF scale approximately `1/16384`.
At `0x802F69E8–0x802F6A7C`, code looks up each using
`0xC0000260` and `[a0-0xEE4 + 2*d9]`, multiplies each by a different
curve result, divides by `2^14` with signed truncation, and saturates
to signed byte. If the `0xD000C214 != 255` branch proceeds, those two
bytes are later added to another lookup and saturated at
`0x802F6DB4–0x802F6E0A`. The `0x1B78B6` factor also has another
lookup at `0x802CB162–0x802CB1A4`, using `0xC0000408` as its second
input. These uses do not establish actual temperature, lambda, or spark
effects.

### Minimum ignition and efficiency candidates

The XDF calls the signed-byte 8-by-8 maps `0x1B7D5A` / `0x1B7D7C`
`KF_ZWMIN_WSOT` (warm) and `0x1B7DBC` / `0x1B7DDE`
`KF_ZWMIN_KSOT` (cold), both scaled `0.5°`. Their load-labeled axes
are unchanged, but both RPM axes change from
`320, 640, 1216, 1600, 2400, 4000, 5600, 6528` to
`1500, 2000, 2500, 3000, 3500, 4000, 5000, 7000`.
Only `4000 RPM` is common. At the shared `4000 RPM`, `11.8%` knot,
warm changes raw `-13 → 0` (`-6.5° → 0°`) and cold changes
`3 → 0` (`1.5° → 0°`). Warm has 14/64 changed same-index cells but
2/8 changed common-knot cells; cold has 64/64 and 8/8 respectively.

When bit 3 of `[a0-0x11F]` is set, code looks up both maps using
`0xC0000260` and `[a0-0xEE4 + 2*d10]` and stores
`warm + trunc_toward_zero((cold-warm)*w/256)` at
`[a0+0x983+d10]` (`0x802F8454–0x802F84B8`), with runtime unsigned
byte `w = [a0+0x98B]`. Unlike the endpoint-special-cased selectors
above, this arithmetic has no direct-cold special case at `w=255`.
The normal/sport offset below is added to this minimum-map result and
saturated, so these changes are related in the inspected code, not
independent claims about final timing.

The XDF's efficiency-by-timing-difference map `KF_DZW2ETA` at header
`0x1B898C` / cells `0x1B89BA` has unchanged axes and 4/112 changed
signed-halfword cells. One common raw-axis knot `(40, 4506)` changes
`32423 → 32259`; the XDF scales the first axis by `0.1°`, the second
approximately by `1/4096`, and cells by `0.003051851%`. At
`0x802F85E8–0x802F8660`, the code blends a prior candidate with the
minimum-plus-offset result, subtracts it from another signed halfword,
saturates, and uses that difference and another runtime halfword to
look up this efficiency map. This is a downstream relationship, not a
verified ECU-wide final output.

Two further changed ignition-efficiency/knock candidates:

| XDF label | Header / cells | Change and observed use |
|---|---|---|
| `KF_DZW_KOEFF_S_PF1` | `0x1A30C8` / `0x1A30EE` | 5/80 unsigned-halfword cells; axes unchanged. At `0x802C8BB0–0x802C8C32`, a guarded lookup is blended with other table results using `[a0+0x89E]` and `[a0+0x5F1]`. |
| `KL_FK_DZWKR` | `0x1B95E0` / `0x1B95E6` | Both unsigned-halfword cells change `66 → 6554`, axes unchanged; XDF scale is `1/65536`. At `0x8029C4D0–0x8029C4F0` it is looked up using `0xC0000260`; the result is subsequently passed as a coefficient to the stateful helper `0x80289E60`. |

The XDF also labels `0x1BB11B` `KF_DZW2ETA_UM`, an ignition-efficiency
monitoring table: 13/64 byte cells and one axis entry differ. It has not
been traced to a verified caller. This inventory covers the named
candidates investigated here, not every possible ignition calibration or
every use of each map.

### Normal and sport ignition-offset candidates

The XDF calls headers `0x1B7CFE` and `0x1B7D2C` “Burble Ignition
Timing (Normal)” and “Burble Ignition Timing (Sport)”; both have
signed-byte cells scaled by `0.5°`. Both axes change. At the shared
normal-table knot labeled `1500 rpm` and `0 km/h`, the raw cell
changes `8 → -10` (`4° → -5°` with the XDF scale). At the shared
sport-table knot labeled `1500 rpm` and `5 km/h`, it changes
`7 → -4` (`3.5° → -2°`).

When bit 3 of `[a0-0x11F]` is set, `0x802F84BA–0x802F852E`
looks up one of these tables with the signed halfword at
`0xC0000260` and the unsigned halfword at `[a0-0x29B6]`. Bit 2 of
`[a0-0x167]` selects sport when set, normal when clear. The sport
result is additionally multiplied by the runtime byte at
`0xD000BBFF` and divided by `256`; the selected result is then
added to another signed byte and saturated. These paths support
an offset-like role, not a verified final ignition angle or audible
effect. Runtime flags, inputs and scheduling are unresolved.

### Normal, Sport and Sport+

The mode names in this section are XDF labels, not a verified mapping
from the driver's button to every ECU selector. “Normal” and “Comfort”
are not assumed to be interchangeable. In particular, the XDF has
separate normal and sport ignition-offset maps, but no independently
identified Sport+ ignition-offset map. The internal code `3` association
below is a candidate for Sport+, not proof of its dashboard selection.
For the separately documented vehicle-level modes, exhaust flaps and
manual rev matching, see the [driver-facing summary](../driver-modes/S55_sport_torque_map_research.md#driver-facing-behavior-versus-ecu-evidence).

#### Side-by-side: what the calibrations and traced paths affect

The columns identify XDF labels and candidate associations, **not**
measured driver-mode behavior. Where a button mapping is missing, a table
title is not proof that the corresponding mode selects it. “Unchanged”
means Base versus CS, not that the Normal, Sport and Sport+ values match.

| Feature | Normal | Sport | Sport+ | Evidence and limits |
|---|---|---|---|---|
| Driver torque gradient | Button mapping unknown. | Sport-labeled gradient map `0x1A6A48`. | Sport+-labeled gradient map `0x1A6C90`; selected when internal code is `3`. | Other codes select the Sport-labeled map; its downstream application is guarded. At raw axes `(1, 2400)` the cells are `1.000` and approximately `1.200` respectively by the XDF scale. Both maps and axes are unchanged Base/CS, but differ in the supplied HG-US image. Code `3` remains a candidate Sport+ association, not a measured acceleration change. |
| Ignition-offset candidate | Normal-labeled map `0x1B7CFE`. | Sport-labeled map `0x1B7D2C`. | No separately identified Sport+ map. For internal code `3`, the traced lookup sets the flag that selects the Sport-labeled map. | Offset is applied only under the runtime enable and other conditions. Code `1` or `2` clears that flag on the traced producer path; button mappings, other writers and scheduling are not established. The Sport result is runtime-weighted. Both maps change Base/CS. |
| Sound-labeled duration | Normal-labeled curve `0x1AB958`: at shared raw input `50`, `0 → 2 s`. | Sport-labeled curve `0x1AB946`: at shared raw input `50`, `4 → 3 s`. | No separately identified Sport+ duration curve; code `3` sets one input to the Sport-curve selector on the traced path. | Sport curve is selected by the ignition flag **or** `[a0+0x4B5] == 2`; otherwise Normal is selected. Axes also change, input units are uncertain, and multiple enable guards apply. This is not proof of audible exhaust behavior. |
| Minimum-load candidate | No driver-Normal mapping established. | Sport-labeled curve: XDF `30%` at `5000 RPM`. | Sport+-labeled curve: XDF `40%` at `5000 RPM`. | Both curves and axes are unchanged Base/CS. Mask-controlled code can use both and take a maximum; one-table-per-button selection and physical effect remain unproven. |
| Pedal / requested torque | Dashboard mapping unknown; the internal selector can settle on an Eco-labeled family. | Sport-labeled pedal maps and a Sport-labeled rear-wheel requested-torque candidate exist. | No separately labeled Sport+ pedal map identified; internal code `3` settles on the Sport-labeled family. | Codes `1`, `2`, `3` lead to Eco, Comfort, Sport respectively after settling; the dashboard mapping is unverified and transitions can blend. All eight Eco, Comfort and Sport structures are unchanged Base/CS. One cell of the requested-torque candidate changes from XDF `9% → 12.5%` at `0 km/h`, approximately `5%` input; resulting throttle response is unverified. |
| Boost-bias candidate | No physical button mapping established. | Sport-labeled curve changes from XDF approximately `1.10 → 1.60` at `1500 RPM`. | No independently verified Sport+ association. | A different selector chooses this curve for values `1` and `3`; a delayed driver-mode code can feed it, subject to overrides. See the [boost trace](../driver-modes/S55_boost_offset_research.md). The value is dimensionless, not a proven boost-pressure command. |
| Cooling / other vehicle settings | No driver-mode assignment established. | No driver-mode assignment established. | No driver-mode assignment established. | The changed high coolant-target curve has a traced selection path, but its selector is not linked to these buttons. Steering, dampers, transmission and other module behavior are outside what these binary traces establish. |

#### Internal selector trace

At `0x80232B10–0x80232B20`, `[a0+0x485]` initializes from file byte
`0x1AE825`, which is `1` in both images. At
`0x802E8C12–0x802E8CFE`, conditional state logic can cycle a candidate
`1 → 2 → 3 → 1` and write the selector. Its final source depends on
the stored override byte `0x1AE823`: it is `0` in both images, selecting
a runtime-derived byte rather than the fixed value `0x1AE824 = 1`, if
the stored flash bytes are read without overlay. The initiating signal
and relationship to the driver's controls are not independently verified.

At `0x802D18DE–0x802D1910`, the low nibble is used with the byte lookup
at file header `0x1A9FA4`; helper `0x80288B04` performs a breakpoint
lookup. The unchanged axis is `0..15`, and for selector codes `1`, `2`
and `3` the stored results are `2`, `0` and `1`, respectively. The
producer writes bit 2 of `[a0-0x167]` according to whether the result
equals `1`: code `3` sets it, while `1` and `2` clear it on this path.
Ghidra and radare decode the preceding branch as a test of bit 15 after
an unsigned byte load; Ghidra eliminates that branch as unreachable.
Other writers, call order, live state and overlays have not been ruled out.
The offset consumer and the separate duration selector are detailed below.

The same selector also reaches the XDF-labeled pedal-map calculations.
At `0x802D19E2–0x802D1A06`, codes `1`, `2`, `3` become internal values
`2`, `0`, `1`; `0x802D1B8E–0x802D1CBA` uses the value with the
calibration at `0x1A9B98`, transition state and runtime inputs to prepare
flags and weights before calling `0x802D128C`. Its gated lookups at
`0x802D136C–0x802D147C` use the Sport-labeled pair with headers
`0x1A9650` / `0x1A97A2` and Comfort-labeled pair
`0x1A98F4` / `0x1A9A46`. It also uses Eco-labeled pairs
`0x1A9108` / `0x1A925A` and `0x1A93AC` / `0x1A94FE`, selected by
`[a0+0x4B7]`. The entries at `0x1A9B98` set the blend targets:
after settling, codes `1`, `2`, `3` select Eco, Comfort, Sport
respectively. Transitions can blend them. This is not a one-to-one
mapping from dashboard buttons to maps or a measured throttle response.
See the [pedal-map comparison](../driver-modes/S55_pedal_map_tables.md)
for the table entries and the supplied HG-US comparison.

| XDF-labeled feature | Base → CS comparison |
|---|---|
| Normal ignition offset, cells `0x1B7D14` | 24/24 signed-byte cells change; both axes change. Example at shared `1500 RPM`, `0 km/h`: `4° → -5°`. |
| Sport ignition offset, cells `0x1B7D42` | 18/24 cells change; both axes change. Example at shared `1500 RPM`, `5 km/h`: `3.5° → -2°`. |
| Normal duration curve, cells `0x1AB962` | Axis and 3/4 cells change. At the one shared raw axis knot `50`, raw duration `0 → 200`, or `0 → 2 s` by the XDF. |
| Sport duration curve, cells `0x1AB950` | Axis and 3/4 cells change. At shared raw knot `50`, raw duration `400 → 300`, or `4 → 3 s` by the XDF. |
| Normal / Sport MT speed thresholds, `0x1889E4` / `0x1889E2` | Both raw `100 → 800`, or `10 → 80 km/h` by the XDF; conditional use is described below. |
| Sport / Sport+ minimum-load curves, `0x196F9A` / `0x196F80` | Axes and cells are unchanged between images. At their shared `5000 RPM` knot, Sport is raw `3000` and Sport+ `4000`, or `30%` and `40%` by the XDF. |
| Sport / Sport+ driver-torque gradient multipliers, `0x1A6A64` / `0x1A6CAC` | Both tables and their axes are unchanged between images; this does not mean the two mode tables are identical to one another. |
| Sport boost-bias curve, `0x1AED98` | Axis unchanged; 7/8 cells change. At `1500 RPM`, raw `36045 → 52429`, approximately `1.10 → 1.60` using the XDF's dimensionless scale. |
| Sport boost-target offset, `0x1A232C` | The 36 cells and both axes are unchanged between images. |
| Sport rear-wheel requested-torque candidate, `0x1AC702` | Axes unchanged; 1/120 cells changes at the XDF's `0 km/h`, approximately `5%` input knot: raw `2304 → 3200`, or `9% → 12.5%`. |
| Sport and Comfort pedal maps, `0x1A9682`, `0x1A97D4`, `0x1A9926`, `0x1A9A78` | The four labeled take-off/ordinary tables and their axes are unchanged between images. |
| Eco pedal maps, headers `0x1A9108`, `0x1A925A`, `0x1A93AC`, `0x1A94FE` | The four labeled take-off/ordinary structures and their axes are unchanged between images. |

These are table values, not demonstrated on-road outcomes. The
normal/sport duration curves have raw axes `50, 70, 500, 800` in Base
and `50, 300, 600, 1000` in CS; same-index comparisons after the first
knot compare different inputs. The XDF labels their axis `1/min` and
scales it by `10`, but code uses the same unsigned runtime input
`[a0-0x29B2]` for these curves and for comparison against the two
speed-labeled thresholds. Its physical unit therefore needs independent
verification. The XDF also gives both duration entries the same
`KL_TD_SOUND_MX_SPORT` description despite their different titles.

The XDF also uses the word “Normal” in four maximum-torque curve titles
(`0x1A4A42`, `0x1A4A74`, `0x1ACA28`, `0x1ACA5A`). All four have
changed axes and 12/12 changed same-index cells. At the shared
`5000 RPM` knot, the first, second and fourth change `557 → 612 Nm`,
while `0x1ACA28` changes `560 → 612 Nm`, under the XDF scale. Those
titles may describe normal operation rather than a driver's Normal mode;
their runtime mode association has not been established.

At `0x802D632E–0x802D6346`, the duration selector is true if
bit 2 of `[a0-0x167]` is set **or** `[a0+0x4B5] == 2`.
At `0x802D6516–0x802D6534`, true selects the Sport-labeled duration
header `0x1AB946`, false the Normal-labeled `0x1AB958`. The same
selector chooses the Sport or Normal speed threshold at
`0x802D63AE–0x802D63E2`, but that comparison is used only in one
conditional branch. The ignition-offset selector tests only the bit,
so duration and offset selection are not necessarily identical.

The shared XDF `CW_SOUND` byte at `0x1AB9B6` changes
`0x1E → 0x3F`; the conditional logic at `0x802D63EC–0x802D6456`
tests several of its bits along with runtime state. A transmission-mode
enable curve at `0x1AB998` changes from raw
`0,0,1,0,1,1,0,0,0,0` to ten `1`s; its unchanged axis includes two
entries with raw value `8`, so a duplicate knot must not be interpreted
as two independently selected modes without tracing its lookup.

There is a particularly important static constraint on one enable path:
at `0x802D6464–0x802D6510`, before bit 2 of `[a0-0x11F]` can be set,
the same signed runtime value must be at least the halfword at file
`0x188A06` and at most that at `0x188A04`. The stored bounds are
`8000` and `200` in Base, versus `1000` and `8000` in CS. Thus this
particular condition cannot pass with the stored Base values, while CS
has a nonempty interval. It also has several other guards, and flash
overlays may change the values read; this is not proof of actual sound
or of all enable paths.

At `0x802CBD68–0x802CBD9A`, runtime byte `[a0+0x485] == 3`
selects the Sport+-labeled gradient table, otherwise the Sport-labeled
one; the caller's other conditions and driver-button mapping remain
unresolved. Its guarded downstream scaling, shared-knot examples and
the differing HG-US tables are described in the
[gradient trace](../driver-modes/S55_sport_torque_map_research.md#a-separate-sport-gradient-candidate).
At `0x802AE7E8–0x802AE88E`, mask-controlled paths can use
both the Sport- and Sport+-labeled minimum-load curves and take a
maximum. This does not establish a simple one-table-per-button mapping.
The Sport boost-bias curve is one option in a separate runtime
jump-table selection at `0x802EB290–0x802EB2E4`. Selector
`[a0+0x5F0]` values `1` and `3` select it, while `2`, `4` and
out-of-range values choose other curves. Its input is derived from a
lookup at `0x1AEBE6` using `[a0-0x16F]` and `[a0+0x4B2]`, then
modified by runtime flags and conditional overrides including forced
values `1`, `2`, `3` or `4`. It is a different byte from
`[a0+0x485]`, and its physical driver mode is not established. A later
trace established a conditional data-flow link through a delayed mode code; see the
[boost-offset research](../driver-modes/S55_boost_offset_research.md).

### Coolant-target curves

The XDF labels the four-point curve at header `0x18AFAE`,
axis `0x18AFB0`, and cells `0x18AFB8` as `KL_KFT_HI` /
“Coolant target (high)”. Its axis is labeled `Tamb`, suggesting ambient
temperature, with scale `raw/10`; its cells use `raw/100`. The first
definition does **not** explicitly specify degrees Celsius for either axis
or cells. Assuming both are Celsius gives:

| Image | XDF-scaled axis | XDF-scaled target cells |
|---|---|---|
| Base | `0, 6, 12, 20` | `100, 100, 95, 95` |
| CS | `0, 12, 22, 32` | `100, 95, 90, 85` |

Both axes and cells change, so comparisons must use the same input rather
than the same array index. The lookup helper `0x802884B4` interpolates
between breakpoints and holds the endpoint outside the range. On the
temperature interpretation above:

| Same assumed input | Base lookup | CS lookup |
|---:|---:|---:|
| `0°` | `100°` | `100°` |
| `12°` | `95°` | `95°` |
| `20°` | `95°` | `91°` |
| `32°` | `95°` (held endpoint) | `85°` |

These are lookup values, not measured coolant temperatures.

At `0x80264FF0–0x80265044`, code reads this curve and the neighboring
`KL_KFT_HK` / “Coolant target (high + KFT)” curve at `0x18AFC0`, using
the signed halfword at `0xD000ACA2` as input. The neighboring curve's
axis and cells are unchanged: XDF-scaled axis `0, 6, 12, 20` and cells
`95, 95, 85, 80`.

Ghidra's decompilation of the routine at `0x80264EA4`, checked against
its instructions and jump table, shows two mapped selector codes. At
`0x80264EB0–0x80264F2E`, it indexes bytes at `0x801B35CD` using the
runtime bytes at `0xD000C690` and `0xD000C692`; the first index is
raised to at least 1. In both selector dispatches, code `3` chooses
the changed high curve, code `4` chooses the unchanged high + KFT
curve, and other codes choose other candidates. When both codes are
below 11 and differ, the two selected values are blended using a
runtime byte at `0xD000C698`. The result is stored at `0xD000BAAC`
and `0xD000BABC`. These selector codes are not established physical
operating modes; the inputs, blend state, final target and ECU behavior
remain unverified. This analysis does not establish a change to fan
or water-pump settings.

```mermaid
flowchart LR
    Input["Signed runtime input<br/>0xD000ACA2"] --> High["High curve<br/>0x18AFAE: changed"]
    Input --> HK["High + KFT curve<br/>0x18AFC0: unchanged"]
    High --> Select["Two mapped selector codes<br/>and other candidates"]
    HK --> Select
    Other["Other candidate values"] --> Select
    Select --> Blend["Conditional blend<br/>0xD000C698"]
    Blend --> Result["Stored result<br/>not a measured temperature"]
```

### Start-valve-lift candidate: lookup and input traced

The [public XDF](#cross-check-against-a-public-xdf) labels the 8-by-8
structure at header `0x1A1A80`, cells `0x1A1AA2`, `KF_HUBESTM`,
“Valvetronic at start”. It assigns the first axis to RPM, the second
to start temperature (`raw/100 °C`), and the unsigned cells to valve
lift (`raw/1000 mm`). These are **XDF interpretations**, not
independently proven physical quantities.

The dimensions and both axes are identical in Base and CS. The first
axis is `120, 230, 320, 480, 660, 720, 900, 1200`; the signed second
axis is `-3000, -2000, -1000, 0, 1000, 3000, 6000, 9000`. All eight
changed cells are at the second-axis `9000` knot:

| First-axis raw / XDF rpm | Base raw | CS raw | Base → CS per XDF, mm |
|---:|---:|---:|---:|
| 120 | 1600 | 4600 | 1.6 → 4.6 |
| 230 | 1600 | 4600 | 1.6 → 4.6 |
| 320 | 1500 | 4500 | 1.5 → 4.5 |
| 480 | 1400 | 4400 | 1.4 → 4.4 |
| 660 | 1000 | 4000 | 1.0 → 4.0 |
| 720 | 1200 | 4200 | 1.2 → 4.2 |
| 900 | 1500 | 4500 | 1.5 → 4.5 |
| 1200 | 1600 | 4600 | 1.6 → 4.6 |

Ghidra confirms a conditional lookup of this exact header at
`0x802C3722–0x802C3736`, using signed halfwords from `[a0-0x1DA4]`
and `0xC00002DA`. The helper `0x80286D32` brackets signed 16-bit axes
and interpolates unsigned halfword cells. The XDF marks the first axis
unsigned; its stored values are all below `32768`, so that distinction
does not change these knots.

The path is reachable with the stored bytes in both images: `0x1A22A8`
is `0x18`, allowing the enclosing table branch; `0x1A22A1` is `0x05`,
enabling the candidate selection and its separate multiplier curve.
For this specific lookup, bit 3 of `[a0-0xBC7]` and bit 2 of
`[a0-0x860]` must both be clear. Other runtime branches and possible
flash overlays remain important.

The selected result is multiplied by the unchanged unsigned curve at
header `0x188324`, indexed by `0xD000AC5E`, shifted right 15, and
saturated unsigned (`0x802C3702–0x802C3746`). Another conditional
addition uses halfword `0x18834C`, stored zero in both images, before
the result is copied to `[a0-0x1DAE]`. For a **hypothetical** exact
first input of `900`, second input of `9000`, and multiplier-curve
input `4800`, the curve cell is `55378` in both files. Assuming the
stored bytes and stated guards, that calculation gives raw
`2535 → 7605` at `[a0-0x1DAE]`; it is not a measured or final valve
position.

The first input comes from `[a0-0x1DA4]`: with the stored zero byte at
`0x1A229F`, the routine obtains it through a stateful filter of
`0xC0000260`, with a coefficient from the unchanged curve at `0x1A2148`.
The second input has two inspected producers,
`0x80354316–0x80354330` and `0x803545E4–0x803545FE`, both computing
`75 * unsigned_byte[0xC0003CA3] - 4800` and storing the low halfword
at `0xC00002DA`. For example, byte `184` produces raw `9000`. One
producer of `0xC0003CA3` selects among other runtime bytes and a fallback
(`0x80319AE2–0x80319C27`); other writers exist, so this does not prove a
sensor identity, a start-time capture, or scheduling. The conversion is
consistent with, but does not independently establish, the XDF's
temperature scale. The table's only changed column is the XDF-labeled
`90 °C` knot; ideal interpolation between `60` and `90 °C` would also
differ, but actual fixed-point rounding and live values matter.

The full lookup routine `0x802C3284–0x802C402B` and the two conversion
producer routines are byte-identical across the images. These
observations close the **lookup-path** gap for this XDF candidate, not
the physical-signal, activation, or vehicle-behavior gaps. Both
headers are also labeled in the local Ghidra project and
[annotation replay script](../../ghidra_scripts/README.md).

To reproduce the raw comparisons, run from the repository root with the two
local files present:

```sh
python3 - <<'PY'
from pathlib import Path
from struct import unpack_from

base, cs = (Path(name).read_bytes() for name in (
    "bmw/510_S55_BG2_EU6_DKG_254.bin", "bmw/510_S55_CSL_EU6_DKG_254.bin"))
assert base[0x1a1a80:0x1a1aa2] == cs[0x1a1a80:0x1a1aa2]
assert base[0x1a1a80:0x1a1a82] == bytes((8, 8))
axes = unpack_from("<8h", base, 0x1a1a82), unpack_from("<8h", base, 0x1a1a92)
cells = [unpack_from("<64H", image, 0x1a1aa2) for image in (base, cs)]
changes = [(axes[0][i // 8], axes[1][i % 8], a, b)
           for i, (a, b) in enumerate(zip(*cells)) if a != b]
assert len(changes) == 8 and all(second == 9000 and b - a == 3000
                                 for _, second, a, b in changes)
assert changes[6] == (900, 9000, 1500, 4500)
assert all(image[0x1a229f] == 0 and image[0x1a22a1] == 5
           and image[0x1a22a8] == 0x18 for image in (base, cs))
assert base[0x188324:0x188336] == cs[0x188324:0x188336]
assert unpack_from("<H", base, 0x18832e)[0] == 55378
assert base[0x2c3284:0x2c402c] == cs[0x2c3284:0x2c402c]
print("Changed knots (first axis, second axis, Base, CS):", changes)
print("Example scaled raw:", (1500 * 55378) >> 15, (4500 * 55378) >> 15)
PY
```

### Additional XDF-only candidates

These changed entries were compared by XDF cell spans but have not yet been
independently traced through their full operating paths. Counts are changed
cells, not changed bytes; changed axes make same-index comparisons unreliable.
The `0x1BA01E` reference-image difference noted above further limits
confidence in that particular definition.

| XDF label | Cell offset | Changed cells | Axis status |
|---|---|---:|---|
| Driver torque request 2 (AT) | `0x1BA01E` | 96 / 256 | Unchanged |
| Driver torque request monitoring 2 (AT) | `0x1BA61E` | 240 / 256 | Unchanged |

Labels such as “burble” do not prove an audible effect, and “AT” does not
establish which transmission path runs.

### RPM versus g/s: shared axis and sampled-interval evidence

For the paired 6-by-6 tables `0x1A7E16` and `0x1A7F6E`, the original
XDF titles say “Boost Limit multiplier (RPM)”, but their first-axis unit
was `g/s` with `raw/3.6`; their second is `°C` with `raw*0.1`. At
`0x802FC5FE..632`, both receive signed `C0000260` as their first input.
The helper brackets the first signed axis at each header `+2`
(`0x801A7E18` and `0x801A7F70`). At `0x802F51B0..BA`, the same
unmodified input is passed to the first axis `0x801B541E` of a timing
table labeled `1/min`, `raw*1`. These are conflicting interpretations of
the **same raw quantity**, not evidence that the boost axes are swapped.
The CSL boost knots are `4000, 5500, 6000, 6500, 7000, 8000`; the timing
axis spans `400..7500`, with ordinary engine-speed-like breakpoints.
Thus `4000` cannot simultaneously mean `4000 rpm` and `1111.1 g/s`
without a physical conversion not present in these lookup calls.

The producer offers independent support for a **rotational-speed
candidate**, rather than simply repeating the XDF label. `0x80098D5A`
subtracts adjacent entries of a 62-entry circular sample array modulo
`2^28`; `0x8009913C` scales the differences and `0x800FBA34` sums
selected intervals, sometimes excluding the largest. The latter supplies
six- and 20-interval aggregates to `0x800F8856` at `0x800F8BDE..BF6`
and `0x800F8C3C..54`, respectively. The call operands are `0x666`
and `0x1555`. A three-word flash record at `0x80054B48` contains
destination `C0005A00`, source `80020E78`, and length `0x20B0`;
**if** it is the active copy mapping, the two RAM callees correspond to
flash routines `0x80021234` (signed multiply/divide) and `0x80020EF6`
(signed divide, saturating to a halfword). The call instructions and
flash helper instructions support an approximately reciprocal aggregate
with signed rounding and bounding, not a direct mass-flow conversion.
The startup consumer and live RAM contents of this descriptor have not
been verified.

As a consistency check only, if the scaled intervals are microseconds
and the events represent 60 equally spaced positions per revolution,
the six-interval path after the later `>>1` produces approximately
`5,998,356 / aggregate_us` rpm, versus `6,000,000 / aggregate_us` for
that geometry. The 20-interval path similarly produces approximately
`19,998,182 / aggregate_us`, versus `20,000,000 / aggregate_us`.
These calculations ignore integer rounding and saturation; the clock,
event geometry and physical input are **not independently identified**.
The ring contains 62 slots, which is not proof of 60 physical teeth.
The separate selected/fallback paths and actual scheduling also matter.
Consequently `g/s` and `raw/3.6` are very likely erroneous metadata, and
`raw*1 rpm` is the stronger working interpretation, but neither an
authoritative crank-speed identity nor the precise scale is proven. The
tracked `00001A841D2801.xdf` has been corrected to `rpm`, `X` for both
main tables and their autogenerated Y-axis views; this is a working
interpretation, not an independent measurement.

The same correction applies to `00001A841D1401.xdf` for program
`1a84-029.020.001`. In the separately supplied reference image
`00001A841D1401_original.bin` (SHA-256
`3e57098263d657eb56f9fa89dd3c3cb034ce206994caaac1a4906b27e12f3707`,
reported by its embedded label as Base manual US calibration
`260c-029.020.242`), `0x802FC272..2F0` passes `C0000260` to
the first axes of headers `801A7DDA` and `801A7F32`; the helper at
`80286ADE` advances past the header before bracketing that input. At
`0x802F4E82..8C`, the same input is passed to the main timing header
`801B53E0`, whose XDF first axis is `1/min`, `X*1`. The original boost
definitions at `1A7DDC` and `1A7F34` instead said `g/s`, `x/3.6`.
Both main and autogenerated Y-axis entries are corrected to `rpm`, `X`.
The image label is provenance, not proof of what is installed in a car;
the older program package was not independently XML-mapped here.

For the 6-by-6 cells, the XDF factor is approximately `raw/16384`; the
later `/2^15` multiply involves another lookup and does not establish
axis units or an unambiguous end-to-end cell scale. This evidence concerns
common program `1a84-029.040.001`, not live selector behavior or a
manual-calibration transfer.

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
see the [XDF-guided analysis](#modeled-torque-and-dct-labeled-ceilings).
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
[XDF interpretation and downstream state update](#wastegate-integral-factor-candidate-and-its-state).

## Reproduction

From the repository root, run the byte diff and inspect the first referenced tables:

```sh
radiff2 -n bmw/510_S55_BG2_EU6_DKG_254.bin bmw/510_S55_CSL_EU6_DKG_254.bin
radiff2 -q bmw/510_S55_BG2_EU6_DKG_254.bin bmw/510_S55_CSL_EU6_DKG_254.bin > Base_vs_CS.new.txt
r2 -q -c 's 0x1a7bee; px 312' bmw/510_S55_BG2_EU6_DKG_254.bin
r2 -q -c 's 0x1a7bee; px 312' bmw/510_S55_CSL_EU6_DKG_254.bin
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 's 0x802fd248; pd 12; s 0x802870f2; pd 35' bmw/510_S55_BG2_EU6_DKG_254.bin
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pd 48 @ 0x80282a6c; pd 65 @ 0x802fd244' bmw/510_S55_BG2_EU6_DKG_254.bin
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pd 24 @ 0x802ece68; pd 24 @ 0x802f5ea2' bmw/510_S55_BG2_EU6_DKG_254.bin
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pd 125 @ 0x802ae8fa; pd 55 @ 0x802ec2de; pd 45 @ 0x802f84ba' bmw/510_S55_BG2_EU6_DKG_254.bin
python3 - <<'PY'
import struct
base = open("bmw/510_S55_BG2_EU6_DKG_254.bin", "rb").read()
cs = open("bmw/510_S55_CSL_EU6_DKG_254.bin", "rb").read()
print("Load selectors:", base[0x197067], cs[0x197067])
print("Load constants:",
      struct.unpack_from("<h", base, 0x183e72)[0],
      struct.unpack_from("<h", cs, 0x183e72)[0])
axis_base = struct.unpack_from("<16H", base, 0x1afaae)
axis_cs = struct.unpack_from("<16H", cs, 0x1afaae)
assert axis_base[1:] == axis_cs[:-1]
cells_base = struct.unpack_from("<320H", base, 0x1aface)
cells_cs = struct.unpack_from("<320H", cs, 0x1aface)
aligned = [(cells_base[16 * row + col + 1], cells_cs[16 * row + col])
           for row in range(20) for col in range(15)]
print("Unchanged cells at common flow knots:",
      sum(a == b for a, b in aligned), "/", len(aligned))
PY
```

For the ignition and mode-specific comparisons, this independent check
reads the dimensions, axes and row-major cells from each image and
aligns shared knots before comparing values:

```sh
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pD 0x1ac @ 0x802f5150; pD 0xe4 @ 0x802f8454' bmw/510_S55_BG2_EU6_DKG_254.bin
r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pD 0x200 @ 0x802f69b0; pD 0x126 @ 0x802d640e' bmw/510_S55_BG2_EU6_DKG_254.bin
python3 - <<'PY'
import struct

base = open("bmw/510_S55_BG2_EU6_DKG_254.bin", "rb").read()
cs = open("bmw/510_S55_CSL_EU6_DKG_254.bin", "rb").read()

def table(data, offset, cell_format):
    rows, cols = data[offset:offset + 2]
    row_axis = struct.unpack_from(f"<{rows}H", data, offset + 2)
    col_axis = struct.unpack_from(f"<{cols}H", data, offset + 2 + 2 * rows)
    cells = struct.unpack_from(
        f"<{rows * cols}{cell_format}", data, offset + 2 + 2 * (rows + cols))
    return row_axis, col_axis, cells

def compare(offset, cell_format, expected_index, expected_common):
    r1, c1, z1 = table(base, offset, cell_format)
    r2, c2, z2 = table(cs, offset, cell_format)
    index = sum(a != b for a, b in zip(z1, z2))
    common = [(z1[i * len(c1) + j], z2[r2.index(r) * len(c2) + c2.index(c)])
              for i, r in enumerate(r1) for j, c in enumerate(c1)
              if r in r2 and c in c2]
    changed = sum(a != b for a, b in common)
    assert (index, changed, len(common)) == (expected_index, *expected_common)
    print(hex(offset), "same-index:", index,
          "common knots:", changed, "/", len(common))

compare(0x1b541c, "b", 108, (108, 400))
compare(0x1b5b32, "b", 114, (114, 320))
compare(0x1b3e76, "b", 140, (20, 60))
compare(0x1b7606, "b", 21, (21, 320))
compare(0x1b77f2, "b", 1, (1, 64))
compare(0x1b7854, "h", 11, (6, 18))
compare(0x1b78b6, "h", 6, (4, 8))
compare(0x1b7d5a, "b", 14, (2, 8))
compare(0x1b7dbc, "b", 64, (8, 8))
compare(0x1b898c, "h", 4, (4, 112))
compare(0x1a30c8, "H", 5, (5, 80))

u16 = lambda data, offset: struct.unpack_from("<H", data, offset)[0]
assert [(u16(d, 0x188a06), u16(d, 0x188a04)) for d in (base, cs)] == [
    (8000, 200), (1000, 8000)]
assert [(u16(d, 0x1889e2), u16(d, 0x1889e4)) for d in (base, cs)] == [
    (100, 100), (800, 800)]
assert (base[0x1ab9b6], cs[0x1ab9b6]) == (0x1e, 0x3f)
print("Mode thresholds and codeword verified")
PY
```

## Open questions

| Question | Evidence still needed |
|---|---|
| Which lookups actually run? | Trace input producers, gate values, scheduling and overlay state on the ECU |
| What do the runtime signals mean? | Verify the candidate `a0` base at the inspected calls and trace inputs and outputs |
| How are Normal, Sport and Sport+ encoded? | Trace the producers of `[a0-0x167]`, `[a0+0x485]`, `[a0+0x4B5]`, selectors and overlay state |
| Are names and scales correct? | Obtain an exact-match A2L/DAMOS or independently validated definition |
| Is the physical memory map correct? | Check matching BMW packaging metadata or ECU observations |
| What changes in vehicle behavior? | Controlled measurements; static tables alone cannot establish this |

Neither filenames nor table shapes establish a 2014/2022 software comparison,
an emissions function, a power difference, or a safe calibration to flash.
