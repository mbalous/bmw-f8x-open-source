# S55 Sport-mode torque-map research

## Scope and sources

This read-only investigation focuses on local `Base.bin` and
`CS.bin`; all four [mapped full images](../general/S55_vehicle_DME_identifiers.md)
are DKG. Factory manual data comes from the `260a` and `38a8` packages.
The four forum names and mode/transmission associations below are working
hypotheses, not conclusions from the code.

## Driver-facing behavior versus ECU evidence

The S55 engine modes are **Eco**, **Comfort**, and **Sport**. Use this
cross-reference when reading the pedal-map and telemetry notes:

| S55 engine mode | In-car engine setting | Settled pedal-map selector in the binary trace |
|---|---|---|
| Eco | Comfort (the default setting BMW M calls Efficient) | `1` → Eco-labeled family |
| Comfort | Sport | `2` → Comfort-labeled family |
| Sport | Sport+ (Sport Plus) | `3` → Sport-labeled family |

The in-car correspondence is the reported technical-document mapping.
The selector column comes from the
[pedal-map trace](S55_pedal_map_tables.md#what-ghidra-establishes-about-selection),
not from a live capture of the engine setting and selector together.
Preserve literal XDF labels when referring to other tables: an XDF label
such as “Sport” or “Normal” does not by itself assign a table to a mode.

[BMW M's M4 setup description](https://www.bmw-m.com/en/topics/magazine-article-pool/how-to-use-m-setup.html)
uses Efficient, Sport, and Sport Plus and describes wider exhaust flap
opening in the latter two settings. The
[S55 engine training manual](https://s3.amazonaws.com/s3.bimmerfile.com/wp-content/uploads/2015/01/S55-Engine.pdf)
uses Normal, Sport, and Sport+ in its exhaust-system discussion (§8.2.1).
Neither passage identifies calibration tables or selector codes.

The F80/F82 technical training manual describes manual-transmission
engine-speed adaptation for gear changes and states that the in-car
Sport Plus setting (S55 Sport) disables it:
[manual-transmission description](https://www.manualslib.com/manual/4598445/Bmw-F80.html?page=42#manual),
[Sport Plus behavior](https://www.manualslib.com/manual/4598445/Bmw-F80.html?page=43#manual).
The manual does not identify the rev-matching switch in these firmware
images.

A forum excerpt gives the following proposed associations for torque
request and Sport-mode sensitivity. Offsets point to **cells**, not headers:

| Reference name | Forum's in-car setting / transmission | Cell offset |
|---|---|---:|
| `KF_MDR_ABV` | Efficient / manual | `0x1AC65C` |
| `KF_MDR_ABV_AT` | Efficient / automatic | `0x1AC5C2` |
| `KF_MDR_ABVS_AT` | Sport and Sport+ / automatic | `0x1ABEE2` |
| `KF_MDR_ABVS` | Sport and Sport+ / manual | `0x1ABF7C` |

The source also claims that these tables must be considered together with
torque-request tables, and that Sport+ is affected by boost-request offset
tables. These claims are leads, not verified descriptions of the complete
runtime behavior.

The excerpt corresponds to a post in this
[SpoolStreet thread](https://www.spoolstreet.com/threads/has-anyone-else-noticed-the-throttle-tables-in-the-mhd-s55-xdf-are-broken.9614/).
The full post was not independently retrieved.

## What is actually in the four images

At each reported cell offset, the bytes immediately preceding it fit a
10x6 table: two dimension bytes, ten little-endian 16-bit row-axis values,
six little-endian 16-bit column-axis values, then 60 little-endian 16-bit
cells. The structure is 154 bytes in total. The lookup code described below
uses the corresponding headers, supporting this interpretation.

| Reference name | Header offset | Cell range, inclusive | Base / ZCP / CS / GTS |
|---|---:|---:|---|
| `KF_MDR_ABV` | `0x1AC63A` | `0x1AC65C–0x1AC6D3` | Identical |
| `KF_MDR_ABV_AT` | `0x1AC5A0` | `0x1AC5C2–0x1AC639` | Identical |
| `KF_MDR_ABVS_AT` | `0x1ABEC0` | `0x1ABEE2–0x1ABF59` | Identical |
| `KF_MDR_ABVS` | `0x1ABF5A` | `0x1ABF7C–0x1ABFF3` | Identical |

“Identical” covers each whole 154-byte structure, including dimensions,
axes and cells, not merely the first few bytes. It does **not** mean all
four different tables have the same axes or that the ECU behaves identically
in all modes.

In every image, all ten rows of all four tables have these raw cell values:

```text
0, 5120, 10240, 15360, 20480, 25600
```

The raw first-axis values are the same in all four tables:

```text
0, 30, 100, 200, 400, 600, 900, 1200, 1600, 2400
```

For the second axis, the forum's `ABVS_AT` table has
`0, 819, 1638, 2253, 2867, 4096`; the other three use
`0, 819, 1638, 2458, 3277, 4096`. Therefore identical cell rows do not imply
identical interpolated outputs. For example, ideal linear interpolation at
the raw second-axis input `2253` gives `15360` for `ABVS_AT` and about
`14080` for the other three, before ECU-specific rounding. The axis names,
units and scales for these four structures are **not independently verified**;
these raw numbers are not a measured torque or throttle response.

## Ghidra and radare2: lookup and selection

Ghidra 12.2 analyzed `Base.bin` at working image base `0x80000000` using
`tricore:LE:32:default`; important instructions were cross-checked with
radare2 `tricore.cs`. File offsets in this note map to that working base
plus the offset. The code regions `0x2D6C14–0x2D7F33`,
`0x287572–0x2875D1`, and `0x287A0A–0x287A69` are byte-identical across
the four images. This does not establish live ECU scheduling or overlay state.

The local Ghidra project contains saved research names for Base and CS. The
[annotation replay script](../../ghidra_scripts/README.md) versions those names without
uploading the firmware-containing project databases.

In `FUN_802d6c14`, the conditional path at `0x802D789C–0x802D790A`:

1. Selects header `0x1AC5A0` when the byte at `[a0+0x4B9]` is zero, or
   `0x1AC63A` when it is nonzero, and calls `FUN_80287572`.
2. Depending on the sign of the value at `[a0-0x153C]`, selects either
   the pair `0x1AC230` / `0x1AC2CA`, or the reported Sport pair
   `0x1ABEC0` / `0x1ABF5A`; the same `[a0+0x4B9]` byte chooses within
   the pair. It calls the same lookup helper.
3. Combines the two lookup results using a runtime byte at `[a0-0x105]`,
   then continues through further calculations. Selection and blending
   are conditional, not a proven fixed one-table-per-button mapping.

Under the forum hypothesis, the zero branch corresponds to
automatic and the nonzero branch to manual. This assignment has not
been independently established from the binary. The producers of the
selector and blend state are traced below; none has yet been linked
conclusively to a dashboard button.

`FUN_80287572` reads the dimension and axis fields and calls interpolation
helpers. In another gated path, `FUN_802d7a82` calls `FUN_80287a0a` on
the same 10x6 structures around `0x802D7DB2–0x802D7E5A`. Its helper
`FUN_80287FEA` searches table values and `FUN_8028AAC6` interpolates an
axis, consistent with an inverse lookup; this is not proof of the physical
meaning or activation of the returned value. Ghidra's inferred TriCore
types and arithmetic should not be treated as authoritative without checking
the instructions.

### Selector and blend-state producers

The following is a static trace in Base; the same code and calibration bytes
for the specific paths and curves described here are present in all four
images. This is not a measurement of live RAM or overlay values.

* `[a0+0x4B9]` selects the torque table pairs. See
  [coding RAM to selector flags](S55_shift_selector_research.md#coding-ram-to-selector-flags)
  for initialization, packer divergence and the exact predicate.
* In `FUN_802d6c14`, `0x802D75B6–0x802D75EC` updates the signed
  16-bit state `[a0-0x153C]` toward a lookup target, using a second
  lookup as the increment or decrement and limiting the step to the
  target. The target and step use flash structures at `0x1ABB84` and
  `0x1ABAD0`; the sign is therefore a computed state, not itself
  a directly verified mode flag.
* Immediately afterward, `0x802D75EE–0x802D7614` passes that signed
  state to curve `0x1AC982` through `FUN_80288608` and stores the result
  in `[a0-0x105]`. The unchanged curve has six signed raw breakpoints
  `(-32768, -328, 0, 328, 32765, 32765)` and byte outputs
  `(255, 255, 0, 255, 255, 255)`. The helper clamps at and beyond the
  first and last breakpoints; the duplicate last breakpoint has the same
  output in both entries.
* The blend is a fixed-point combination: starting with the first lookup
  result, it adds approximately `(second - first) * weight / 256`,
  with integer rounding. Thus `0` chooses the first result and `255`
  is near, but not mathematically identical to, the second. The sign
  chooses which second table pair is used; the curve makes the blend
  zero at signed-state zero. Exact physical units and the ultimate cause
  of state transitions remain unknown.

The [shared wrapper](S55_shift_selector_research.md#connection-to-an-internal-mode-selector)
calls the mode producer before `FUN_802d6c14`. `FUN_8029ead0` separately
calls `FUN_802d7a82`; relative scheduling between wrappers is unknown.

### Link from the internal mode selector to the blend

The [mapped status byte](S55_shift_selector_research.md#connection-to-an-internal-mode-selector)
`[a0-0x167]` also feeds the blend. At `0x802D19AC–0x802D19E0`, the routine writes
the second input to both state tables, `[a0-0x168]`, as follows:

| Condition, in priority order | Raw input to state tables |
|---|---:|
| Bit 2 of `[a0-0x167]` set | `base + 3` |
| Otherwise bit 3 set | `base + 6` |
| Neither bit set | `base` |

`base` is `2` when `[a0+0x4B9]` is nonzero; otherwise it is
`[a0-0xC18]` when that byte is below `3`, or `0`.

The first input to the state tables is byte `0xD000BCA9`; in the observed
producer paths it is copied from `0xC0003E4B`, whose meaning is unresolved.
Both structures have byte axes `0..7` and `0..8,8` and signed 16-bit cells.
The table lookup indexes cells as `first_axis_index * 10 + second_axis_index`.
For **both Base and CS**, the target table `0x1ABB84` has the same
values for every first-axis index: `0` for second-axis entries `0..2`,
`32767` for `3..5`, and `-32768` for `6..8`, including the duplicate
last entry. The step table `0x1ABAD0` contains `32767` in all 80 cells.
The helper clamps axis endpoints; consequently, on these stock structures,
the unresolved first input does not affect the target or step.

Therefore internal selector code `3` sets bit 2 and requests target
`32767`; as the state approaches it, the curve produces a near-full
weight for the nonnegative-sign table pair. With bit 2 clear, bit 3
selects the negative target; with both clear, the target is zero. This
is a code-level connection between the internal selector and the reported
10x6 lookup path. It is consistent with S55 Sport (in-car Sport+) but
does not verify that selecting Sport+ produces code `3` on a live DME.
State update, rounding, branch guards and transmission-related inputs
still matter.

### Further upstream: internal mode-selector controls

`0x802E8C12` uses stored bytes `(1, 0, 1, 1, 3)` at `0x1AE822..26`.
When `[a0-0xBC1].bit0` stays set, `[a0+0x482]` advances `1..4` and
stays above threshold until the input clears. At `3` the flag sets and
the candidate cycles `1 → 2 → 3 → 1`; a guard selects candidate or old.
If `[a0-0xBF7].bit0` is clear, the final selector is `1`; otherwise it
uses the candidate/old value when `[a0-0x69].bit0` is clear or the counter
flag is set, and `[a0-0x70]` otherwise. `0x802218F8` derives those two
override bytes from runtime inputs.

With startup `a0 = D0008E00` (`0x80116020–24`, `0x801160D2–D6`),
the gate and counter input resolve to `D0008209` and `D000823F`.
`0x803550E2–5126` clears `D0008209` bits 0/7 when `D001C837 == 12`,
otherwise sets both; `0x8031F3DE–F3E2` and `0x8031F410–F414` write `12`.
`0x8013A874–A894` also copies `D0000A54.bit5` to the gate and
`D0000B1C.bit6` to the counter input. The order and sources are unresolved.

Guarded producer `0x800A232C–24CE` compares unsigned `[a0-0x58FA]`
against halfwords at `+4/+0xA` through `[a9+0x660]`: below the lower
threshold clears `C0005320`, above the upper sets it, otherwise retains.
`D0000B1C.bit6` is set iff that byte is zero. `0x80063504` contains a
data reference, not execution order. These producer/copy ranges match
Base, CS and HG-US. The pointer target, units and dashboard inputs are unknown.

### Further upstream: configuration states 1, 4 and 8

See the [shared coding trace](S55_shift_selector_research.md#coding-ram-to-selector-flags).
With fresh synchronized flags and packed bit 1 clear, type `1` selects
first/nonnegative headers `0x1AC63A/0x1ABF5A`; `4/8` select
`0x1AC5A0/0x1ABEC0`. A stale mirror or packed word can change that result.

### Independent verification status: requested labels

The associations in the reference table above are hypotheses; this table
records what the binary trace independently
establishes and what remains unverified.

| Subject | What is verified | What remains unverified |
|---|---|---|
| Manual / automatic | The code selects separate table pairs using `[a0+0x4B9]`; upstream configuration states and flags can affect it. | Which live gearbox produces each selector value, including any override or stale-state behavior. |
| Initial and zero-weight states | The internal selector initializes to `1`; independently, a zero blend weight uses the first lookup result. | Whether the first lookup result applies in S55 Eco (in-car Comfort/Efficient) or Comfort (in-car Sport) under live conditions. |
| Code `3` (consistent with S55 Sport / in-car Sport+) | Code `3` requests the positive blend target and, after settling, near-full weighting of the nonnegative second pair. | Live selector response and the complete torque and boost behavior. |

These are static paths through the local DKG-labeled images. Dashboard
transitions and gearbox associations require independent read-only live-state observations or
reliable matching DME signal definitions. A stock 6MT image may provide
useful comparison evidence, but alone does not establish runtime inputs.

## Related tables and Base-to-CS differences

The same gated function also selects 10x12 structures at `0x1AC6D4` /
`0x1AC7F2` and, on one sign branch, `0x1ABFF4` / `0x1AC112`, again
using `[a0+0x4B9]`. On the other sign branch it selects
`0x1AC364` / `0x1AC482`. This supports a **code-level relationship**
between the reported 10x6 tables and additional 10x12 lookups, but does not
by itself prove the forum's exact names, units, physical signals or modes.

Base and CS contain four consecutive structures at these offsets:

| Header | Cell range | Dimensions | Changed cells, Base to CS |
|---|---|---:|---:|
| `0x1ABEC0` | `0x1ABEE2–0x1ABF59` | 10x6 | 0 of 60 |
| `0x1ABF5A` | `0x1ABF7C–0x1ABFF3` | 10x6 | 0 of 60 |
| `0x1ABFF4` | `0x1AC022–0x1AC111` | 10x12 | 38 of 120 |
| `0x1AC112` | `0x1AC140–0x1AC22F` | 10x12 | 0 of 120 |

Their dimensions, ranges and differences come from the binary bytes; the
lookup relationships above come from the disassembled code.

The table below compares raw cells at the same indices; all axes in these
particular structures are unchanged across the four files. ZCP matches Base,
and GTS matches CS, for each listed structure.

| Header offset | Dimensions | Changed cells, Base to CS | Evidence |
|---|---:|---:|---|
| `0x1AC6D4` | 10x12 | 1 of 120 | XDF labels cells at `0x1AC702` `KF_MDR_ABV_S`; raw cell `(0,2)` is `2304 → 3200`. |
| `0x1AC7F2` | 10x12 | 0 of 120 | XDF labels cells at `0x1AC820` `KF_MDR_ABV`. |
| `0x1ABFF4` | 10x12 | 38 of 120 | Selected by the code on one conditional branch; no independent label established here. |
| `0x1AC112` | 10x12 | 0 of 120 | Paired with `0x1ABFF4` in that branch. |
| `0x1AC230` | 10x6 | 40 of 60 | Alternate sign-branch companion to the reported 10x6 tables. |
| `0x1AC2CA` | 10x6 | 0 of 60 | Paired with `0x1AC230`. |
| `0x1AC364` | 10x12 | 33 of 120 | Related lookup on the other sign branch. |
| `0x1AC482` | 10x12 | 0 of 120 | Paired with `0x1AC364`. |

The [public XDF](https://github.com/dmacpro91/BMW-XDFs/blob/54af7a610fc9df0270f4796feb16eceae36a9003/F%20series%20N55%20S55%20N13/00001A841D2801.xdf)
assigns `KF_MDR_ABV` to a **different 10x12 table** than the forum's
10x6 address `0x1AC65C`. The XDF is a third-party definition, not an
authoritative Bosch map; the discrepancy remains unresolved.
For its `0x1AC702` table, its stated cell scaling is raw / 256, yielding
`9 → 12.5` for the example above. The XDF labels and scaling are hypotheses,
not independent proof of the cell's physical effect.

### Which Base/CS differences can this path reach?

For the gated `FUN_802d7a82` 10x12 inverse-lookup branch, the following
selection is confirmed by `0x802D7BCC–0x802D7C2C`. “Changed” refers to
Base versus CS, not to an observed change in engine output.

| `[a0+0x4B9]` | First lookup | Second lookup when signed state is nonnegative | Second lookup when signed state is negative |
|---|---|---|---|
| Zero | `0x1AC6D4`: 1 changed cell | `0x1ABFF4`: 38 changed cells | `0x1AC364`: 33 changed cells |
| Nonzero | `0x1AC7F2`: unchanged | `0x1AC112`: unchanged | `0x1AC482`: unchanged |

Thus, after the internal code `3` path has brought the state to its
positive target, the **zero-selector** branch can use the changed
`0x1ABFF4` map as its heavily weighted second lookup. The nonzero-selector
branch uses unchanged structures in this particular pair. The first lookup
is also blended, guards determine whether this inverse path runs, and
other ECU paths may differ. This does not assign selector values to
transmissions or establish manual gearbox behavior at runtime.

The four forum-addressed 10x6 structures themselves are unchanged between
Base and CS. Their related inverse lookups run on a different branch of
the same guarded calculation than the 10x12 lookups; do not assume both
are simultaneously active. On the negative-state branch, their alternate
`0x1AC230` structure has 40 changed cells for zero selector, while its
nonzero counterpart `0x1AC2CA` is unchanged.

### Factory manual EU6 comparison of companion structures

The supplied `260a` calibration makes a three-way comparison possible.
The table gives differing **bytes**, including headers, axes and cells;
`260b` and `4911` are the Base and CS DKG controls. The `38a8`/`38aa`
Competition manual/DKG pair and the `260c`/`260d` and `38ac`/`38ae`
US pairs match the respective Base manual/DKG structures in every row
below. US CS `4913` matches EU CS `4911` in each listed structure.
The [calibration aliases](../differences/S55_manual_CS_gap_analysis.md#names-used-in-this-report)
combine the XML variant, gearbox and market labels.
This is corroborating byte evidence, not proof of a physical gearbox signal.

| Structure header | Size | `BG2_HG_EU6` / `BG2_DKG_EU6` | `BG2_DKG_EU6` / `CSL_DKG_EU6` | `BG2_HG_EU6` / `CSL_DKG_EU6` |
|---|---:|---:|---:|---:|
| `0x1AC6D4` | 286 | 24 | 2 | 22 |
| `0x1AC7F2` | 286 | 2 | 0 | 2 |
| `0x1ABFF4` | 286 | 0 | 47 | 47 |
| `0x1AC112` | 286 | 19 | 0 | 19 |
| `0x1AC230` | 154 | 0 | 40 | 40 |
| `0x1AC2CA` | 154 | 0 | 0 | 0 |
| `0x1AC364` | 286 | 2 | 45 | 45 |
| `0x1AC482` | 286 | 16 | 0 | 16 |

An important overlap is at cell `0x1AC706` in `0x1AC6D4`: the manual
`260a` already has raw **3200**, matching CS `4911`, while DKG Base
`260b` has raw **2304**. This is the one Base-to-CS cell change noted
above. Its stored axes are identical across the ten checked variants, so
this is the same stored knot, not a shifted-index comparison. The XDF's
`/256` interpretation is `12.5` versus `9`; neither that label nor the
live output is independently established. The rest of the manual table is
not identical to CS.

Conversely, one second-axis knot in header `0x1AC112` is raw `82` in
manual Base and `123` in DKG Base and CS. Its other 11 second-axis knots
and first axis match. Some cells also differ; do not compare identical
array indices as the same operating point at that changed knot.

The existing conditional lookup trace still distinguishes the zero and
nonzero `[a0+0x4B9]` branches. Although the forum hypothesis
associates them with automatic and manual respectively, their live physical
mapping is not proven. The manual factory data and this overlap therefore
do not establish which of these CS-associated tables is selected at runtime.

To reproduce the raw bytes from the supplied packages:

```sh
python3 - <<'PY'
from pathlib import Path
from struct import unpack_from

p = Path("bmw-ecu-archive/psdzdata/swe/swfl")
ids = ("260a", "260b", "4911", "38a8", "38aa",
       "260c", "260d", "4913", "38ac", "38ae")
d = {i: (p / f"swfl_0000{i}.bin.029_040_254").read_bytes() for i in ids}
checks = ((0x1AC6D4, 286, 24, 2, 22), (0x1AC7F2, 286, 2, 0, 2),
          (0x1ABFF4, 286, 0, 47, 47), (0x1AC112, 286, 19, 0, 19),
          (0x1AC230, 154, 0, 40, 40), (0x1AC2CA, 154, 0, 0, 0),
          (0x1AC364, 286, 2, 45, 45), (0x1AC482, 286, 16, 0, 16))
for offset, length, manual_vs_dkg, dkg_vs_csl, manual_vs_csl in checks:
    s = offset - 0x180000
    table = {i: b[s:s + length] for i, b in d.items()}
    difference = lambda first, second: sum(left != right for left, right in zip(first, second))
    assert tuple(difference(table[x], table[y]) for x, y in
                 (("260a", "260b"), ("260b", "4911"), ("260a", "4911"))) == (
                     manual_vs_dkg, dkg_vs_csl, manual_vs_csl)
    assert all(table[i] == table["260a"] for i in ("38a8", "260c", "38ac"))
    assert all(table[i] == table["260b"] for i in ("38aa", "260d", "38ae"))
    assert table["4913"] == table["4911"]
u16 = lambda i, offset: unpack_from("<H", d[i], offset - 0x180000)[0]
assert [u16(i, 0x1AC706) for i in ("260a", "260b", "4911")] == [3200, 2304, 3200]
assert [u16(i, 0x1AC112 + 24) for i in ("260a", "260b", "4911")] == [82, 123, 123]
print("Factory companion structures and selected values verified.")
PY
```

### Axis and output scale: supported hypothesis, not a confirmed definition

The third-party XDF describes `0x1AC6D4` as a 10x12 relative
rear-wheel-requested-moment map with first axis `raw * 0.1 km/h`,
second axis `raw * 0.02441406 %`, and cells `raw / 256 %`.
The inverse code passes the **same runtime first-axis input** to that
10x12 map and to the reported 10x6 maps, and both kinds use the same
inverse helper. The 10x6 second-axis endpoints `0..4096` and cell
endpoints `0..25600` are consistent with the XDF's percent scaling.
This strengthens the hypothesis of comparable units but does not prove
the XDF labels, the physical meaning of the 10x6 second axis, or its
cell scaling.

If those scales apply, the first axis `0..2400` would represent
`0..240 km/h`. The forum's `0x1ABEC0` header would have second-axis
breakpoints approximately `0, 20, 40, 55, 70, 100%`, mapping at every
first-axis row to `0, 20, 40, 60, 80, 100%`. The other three map
approximately `0, 20, 40, 60, 80, 100%` to the same output values.
These are **conditional interpretations of stored numbers**, not measured
pedal position, throttle angle, rear-wheel torque, or vehicle response.

### Example: pedal-map output at 3,000 RPM

See [the interpolated line comparisons and complete RPM/pedal breakpoint
tables](S55_pedal_map_tables.md) for the Comfort-, Sport- and Eco-labeled
maps and the internal selector's relationship to them.

The four 10x6 structures above do not by themselves establish a direct
pedal-position-to-delivered-torque curve. Separate 12x12 structures are
labeled pedal maps in the third-party XDF. It labels headers `0x1A9650`
and `0x1A97A2` Sport take-off and Sport, and `0x1A98F4` and
`0x1A9A46` Comfort take-off and Comfort. Its scales are RPM for the
first axis, raw `* 100/4096` percent for the second axis, and raw
`/ 256` percent for cells. The XDF does not establish that the output
is a percentage of maximum delivered engine or wheel torque.

At the 3,000 RPM row, ideal linear interpolation produces:

| XDF pedal-axis input | Comfort-labeled map output | Sport-labeled map output |
|---:|---:|---:|
| 10% | 13.0% | 10.0% |
| 20% | 15.0% | 14.9% |
| 40% | 33.0% | 35.6% |
| 60% | 50.0% | 59.3% |
| 80% | 80.0% | 88.0% |

These are illustrative **individual map outputs**, not measured throttle
plate position or final torque. The pedal labels and scales come from the
XDF; actual ECU fixed-point rounding may differ. `FUN_802d128c` can select
or blend the labeled maps, and `FUN_802d18de` applies further logic.
Therefore these numbers cannot be assigned unconditionally to dashboard
settings or converted directly to torque without validating the signals
and subsequent calculations. The example compares the stored Comfort and
Sport pedal families (in-car Sport and Sport+), not their live responses.

All four 12x12 structures, including axes and cells, are identical in
Base and CS. Within these binaries the Sport take-off and ordinary
structures are also identical to each other, as are the two
Comfort-labeled structures. The supplied HG-US image shares those four
structures and the Eco pairs; see the linked pedal-map comparison for
the selector trace and a differing upstream override constant. This does
not imply identical complete torque response across these images.

### A separate Sport+ gradient candidate

“Sport+” here is an XDF table label, not a fourth S55 engine mode.

`UpdateStateShapedControlValue` (`0x802CB9DE`) reads selector `[a0+0x485]` at
`0x802CBD68–0x802CBD9A`. Code `3` selects the XDF's
`KF_F_SPORT_PLUS` table at header `0x1A6C90`; all other codes select
`KF_F_SPORT` at `0x1A6A48`. The inputs are unsigned byte
`[a0+0x4B1]` and signed halfword `[a0-0x1234]`. The XDF does not give
these axes physical units. The byte input is now traced through signed-source
conversion and normalization: negative source codes become index `9`,
nonnegative codes cap at `8`, and a stock mode-dependent mask can force `0`.
The manual ratio classifier has six nonzero bands and a seventh `[0,0]`
window; it does not prove that the byte is always a physical forward gear.
See the [conditional index matrix](../differences/S55_manual_CS_priority_audit.md#manual-index-reachability-conditional-code-paths-not-gear-labels).
The signed input's physical source and both inputs' live states remain unverified.
The helper brackets the axes and interpolates unsigned 16-bit cells.
Cells use the XDF scale `raw/4096`, with the first-axis index varying
slowly in memory.

The same investigation now proves that, in six EU6 stock variants, the
priority-table selector reduces to `bool([a0+0x4B7] || [a0+0x4B8])`:
its byte curve is constant `1` and its final lookup rows have constant parity.
This does not identify a dashboard mode or prove a manual selector setting.
Separate RAM type state and packed-word freshness feed those flags;
the enable is a reset-priority latch with a distinct manual request mask.
The linked findings and `priority-path-predicates.csv` record these
dependencies without assigning physical units to the shaped signal.

Both tables and axes are identical between Base and CS, but **not**
identical to each other. Examples at shared raw axis knots:

| First axis, raw | Second axis, raw | XDF “Sport”, raw (scaled) | XDF “Sport+”, raw (scaled) |
|---:|---:|---:|---:|
| 1 | 2400 | 4096 (1.000) | 4915 (1.200) |
| 1 | 3600 | 4915 (1.200) | 6144 (1.500) |
| 0 | 2400 | 4915 (1.200) | 4915 (1.200) |

These are lookup cells, not a prediction of acceleration or throttle
angle. The Sport signed axis contains `4800` where Sport+ contains
`4000`; comparing array indices at that knot would compare different
inputs. In the supplied HG-US image, both tables differ from Base/CS;
its Sport+ byte axis ends `7, 7, 7`, so duplicate knots need special
care and must not be interpreted as three distinct input values.

The multiplier is used only on guarded branches. For example, at
`0x802CE470–0x802CE4E2`, when the runtime condition and bit 5 of
`0x1A74D2` are set, code multiplies the lookup by the selected byte at
`0x1A74C2` for code `3` or `0x1A74C8` otherwise, shifts right 7 and
saturates. Otherwise it uses unity (`0x1000`). The result scales another
intermediate and is shifted right 12 and saturated. In Base and CS
`0x1A74D2 = 0x3F` and those respective scale bytes are `0xC0` and
`0x9A`; the runtime condition still matters. Other branches use
different enable bits and scale bytes.

The same selector and inputs also choose a separate unsigned-byte 10x8
table at `0x1A6C24` for code `3`, or `0x1A6172` otherwise, at
`0x802CBDA8–0x802CBDC6`. In one guarded branch its output is scaled
and used to modify another intermediate; otherwise that factor is
`0x10`. Its physical meaning and units are not identified. These
separate gradient-related paths explain why selecting the same pedal
family would not, by itself, prove identical dynamic response.
The [priority-table trace](../differences/S55_manual_CS_priority_audit.md#downstream-trace-bounded-control-update-and-bulk-range-check)
shows which bounded stateful value these guarded paths can affect and
where later routines consume it. It does not identify a physical torque
signal or a direct actuator command.

The [shift trace](S55_shift_selector_research.md) establishes a conditional
lookup and timer for the XDF's “Rev match” group, not its physical role.
No fan or exhaust-valve command has been tied to this selector.

### A non-monotonic row matters for the inverse lookup

The `0x1AC6D4` first-lookup map has an unchanged local reversal in
**both Base and CS**: at first-axis breakpoint `896`, its first four
second-axis breakpoints are `0, 41, 205, 492`, while the corresponding
cells are `0, 943, 768, 1838`. Thus the raw cell values rise, fall,
then rise. Under the XDF's proposed units, first-axis `896` is
`89.6 km/h` and `943 → 768` is approximately `3.68 → 3.00%`; these
units remain conditional on that definition.

`FUN_80287FEA` searches along the interpolated row from the first cell,
and `FUN_8028AAC6` returns the corresponding second-axis position.
For example, at this exact first-axis breakpoint and inverse input `800`,
the row crosses that value three times; the search encounters the first
crossing, on the `0 → 943` segment. Ideal interpolation there is about
`35` raw second-axis units; ECU integer rounding may differ. This is a
property of the inspected stock structures and helper, not a proven
drivability problem or a CS-specific difference. Runtime gating and
interpolation between first-axis rows may change whether it matters.

The Sport-labeled boost-target offset at `0x1A232C` and boost-bias
candidate at `0x1AED98` share an internal selector, which has a
conditional data-flow link to the driver-mode state. The offset table
is unchanged Base/CS, but a downstream switch differs. See the
[boost-offset trace](S55_boost_offset_research.md) for the conditions,
table values and unresolved live-mode mapping.

## Reproduce the raw comparisons

Run from the repository root; this reads the binaries without modifying them:

```sh
python3 - <<'PY'
from pathlib import Path
import struct

images = {
    "Base": Path("bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin").read_bytes(),
    "CS": Path("bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin").read_bytes(),
}
tables = (0x1AC63A, 0x1AC5A0, 0x1ABEC0, 0x1ABF5A,
          0x1AC6D4, 0x1AC7F2, 0x1ABFF4, 0x1AC112,
          0x1AC230, 0x1AC2CA, 0x1AC364, 0x1AC482)

def decode(data, offset):
    rows, cols = data[offset:offset + 2]
    axes = struct.unpack_from(f"<{rows + cols}H", data, offset + 2)
    cell_start = offset + 2 + 2 * (rows + cols)
    cells = struct.unpack_from(f"<{rows * cols}H", data, cell_start)
    return rows, cols, axes, cells

for offset in tables:
    base = decode(images["Base"], offset)
    print(f"{offset:#08x}: {base[0]}x{base[1]}", end="")
    for name in ("CS",):
        other = decode(images[name], offset)
        assert other[:2] == base[:2]
        changed = sum(a != b for a, b in zip(base[3], other[3]))
        print(f"  {name}: axes_equal={base[2] == other[2]},"
              f" changed_cells={changed}", end="")
    print()

base, cs = images["Base"], images["CS"]
assert list(base[0x1A9FB6:0x1A9FBA]) == [0, 2, 0, 1]
assert struct.unpack_from("<6h", base, 0x1AC984) == (-32768, -328, 0, 328, 32765, 32765)
assert tuple(base[0x1AC990:0x1AC996]) == (255, 255, 0, 255, 255, 255)
for start, end in ((0x1ABAD0, 0x1ABC38), (0x1AC982, 0x1AC996),
                   (0x1A9FA4, 0x1A9FC6), (0x2D18DE, 0x2D1FA8),
                   (0x2D6C14, 0x2D7F34), (0x2EA452, 0x2EA49E),
                   (0x354CBA, 0x354F66), (0x3550E2, 0x3553BE),
                   (0x12EBAC, 0x12EF80), (0x33D918, 0x33D994),
                   (0x0FF71C, 0x0FF8EA), (0x2E8C12, 0x2E8D00),
                   (0x2218F8, 0x221F1A), (0x116020, 0x1160D8),
                   (0x31F3D0, 0x31F440), (0x0B5726, 0x0B573E),
                   (0x0B7832, 0x0B7844), (0x0B8A9A, 0x0B8AAC),
                   (0x0B9AEC, 0x0B9AFE)):
    assert base[start:end] == cs[start:end], hex(start)
assert struct.unpack_from("<I", base, 0x365AC)[0] == 0xD0018B10
assert base[0x365AC:0x365B0] == cs[0x365AC:0x365B0]
assert base[0x1AE822:0x1AE827] == cs[0x1AE822:0x1AE827] == bytes((1, 0, 1, 1, 3))

for offset, expected in ((0x1ABAD0, (32767,) * 10),
                         (0x1ABB84, (0, 0, 0, 32767, 32767, 32767,
                                     -32768, -32768, -32768, -32768))):
    nx, ny = base[offset:offset + 2]
    assert (nx, ny) == (8, 10)
    assert list(base[offset + 2:offset + 2 + nx]) == list(range(8))
    assert list(base[offset + 2 + nx:offset + 2 + nx + ny]) == list(range(9)) + [8]
    cells = struct.unpack_from("<80h", base, offset + 2 + nx + ny)
    assert all(cells[i * ny:(i + 1) * ny] == expected for i in range(nx))

for data in (base, cs):
    rows, cols, axes, cells = decode(data, 0x1AC6D4)
    assert axes[6] == 896 and axes[rows:rows + 4] == (0, 41, 205, 492)
    assert cells[6 * cols:6 * cols + 4] == (0, 943, 768, 1838)
print("Base/CS selector code and state structures match; state cells verified")
PY

r2 -q -a tricore.cs -b 32 -m 0x80000000 \
  -c 'pD 0x36 @ 0x802D19AC; pD 0x76 @ 0x802D75AE; pD 0xB0 @ 0x802D788C; pD 0xB0 @ 0x802D7B84; pD 0x50 @ 0x802EA452' bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin
```

The [manual build gates](../differences/S55_manual_CS_gap_analysis.md#remaining-closure-sequence)
track the missing dashboard/coding source and runtime ordering. The
[residual findings](../differences/S55_manual_CS_gap_analysis.md#residual-conflicts)
record inverse use of `0x801AC364` and conflicts in the axis knots of
`0x801ACA8C/CAA6`, not their output cells.
