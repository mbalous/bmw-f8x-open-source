# S55 boost-offset and selector research

## Scope and confidence

This is a static trace of the local `Base.bin` and `CS.bin`. File offsets
map to Ghidra addresses by adding `0x80000000`. The third-party XDF's names
and units are useful interpretations, not proof of the physical signals.
The forum's four torque-map associations are working hypotheses;
they do not prove which dashboard button produces a selector
value. Base and CS are DKG-labeled; a separate supplied HG-US image is
discussed in the [pedal-map comparison](S55_pedal_map_tables.md), but
its boost paths have not been evaluated here.

**Transfer boundary:** equality of the offset table does not imply equality of
the path: switch `0x801A2310`, selectors, retained state and downstream inputs
matter. The [mode cross-reference](S55_sport_torque_map_research.md#driver-facing-behavior-versus-ecu-evidence)
places S55 Sport at in-car Sport+; live driver-selector behavior remains
unverified.
The [manual specification](../differences/S55_manual_CS_gap_analysis.md#current-static-transfer-specification)
therefore preserves `260a`; no boost behavior is approved from these shared
cells. Remaining closure needs the selector's coding/source, scheduling,
physical input/output definitions and complete manual dependency path.

## The offset table and its use

The XDF calls the 6×6 table at header `0x1A2312`, cells `0x1A232C`,
`KF_DPLDSOLL_SPORT` / “Boost target offset (sport)”. Base and CS contain
the same complete 98-byte structure. The XDF scales the first axis as
RPM, the second as raw/8192, and the unsigned cells as raw/8 hPa. These
are XDF interpretations; the numerical inputs and output below are not
proof of measured boost.

| XDF RPM \ ratio | 1.0500 | 1.2500 | 1.4000 | 1.6200 | 1.8200 | 1.9000 |
|---:|---:|---:|---:|---:|---:|---:|
| 1300 | 520 | 420 | 220 | 90 | 35 | 0 |
| 2000 | 520 | 420 | 220 | 90 | 35 | 0 |
| 2500 | 600 | 600 | 380 | 180 | 70 | 0 |
| 3000 | 600 | 600 | 380 | 180 | 70 | 0 |
| 5000 | 600 | 600 | 380 | 220 | 80 | 0 |
| 6000 | 450 | 450 | 330 | 200 | 0 | 0 |

The ratio headings are rounded; exact raw knots are `8602, 10240, 11469,
13271, 14909, 15565`. At `0x802C425A–0x802C42D0`, code computes a
clamped unsigned ratio from `[a0-0x1EA8] * 8192 / [0xD000AC5E]` when
the denominator is nonzero, then calls the 2D interpolation helper
`0x80286DF2` with the signed halfword at `0xC0000260` and that ratio.
The helper brackets signed 16-bit first-axis and unsigned 16-bit
second-axis values, then interpolates unsigned 16-bit cells. It stores
the result at `[a0-0x1D72]`. When the denominator is zero the code instead
clamps the undivided shifted numerator; do not model this as ordinary
division by zero. ECU integer interpolation and rounding apply.

The table lookup is gated by **internal selector** `[a0+0x5F0]`:

| Selector | Lookup condition | Stored Base / CS switch |
|---:|---|---|
| 1 | Unconditional within the caller's enabled path | — |
| 2 | Byte at file `0x1A230F` is nonzero | `0 / 0` |
| 3 | Byte at file `0x1A230E` is nonzero | `0 / 0` |
| Other | No fresh lookup | — |

When the lookup is not selected, the previous unsigned value at
`[a0-0x1D72]` decreases toward zero by the halfword at `0x188388`,
raw `16` in both files; it is not necessarily zero immediately.
`0x802C42FA` calls the offset update and subsequent computation under
separate runtime mask conditions, so execution and scheduling matter.

At `0x802C40D2`, another pair of 2D lookups is blended, then a ratio is
formed, the offset value is added, and the intermediate is saturated.
An independent switch at `0x1A2311` can replace that result with a
constant; it is `0` in both files. If that switch is clear, another
switch at `0x1A2310` controls additional rescaling and a maximum against
the unscaled intermediate before saturation. **That switch is `0` in
Base and `1` in CS**, even though the offset table itself is identical.
The rescaling uses a runtime denominator at `0xC000068E` (indexed by the
current channel); its zero-denominator branch does not perform division.
Consequently identical table cells do not imply identical downstream
results. The XDF calls this a charge-air-cooler correction switch, but
its exact physical meaning and the downstream delivered boost remain
unverified.

## Connecting the driver selector and boost candidates

The formerly missing connection is now visible, with important runtime
qualifications:

1. `0x802D18DE` maps driver-mode state `[a0+0x485]` to pending code
   `[a0-0x16E]`: `1 → 2`, `2 → 0`, `3 → 1`; other values map to `2`.
   It copies the pending code to active `[a0-0x16F]` only after a
   guarded transition completes.
2. `0x802EAF3E–0x802EAF4A` looks up active `[a0-0x16F]` and
   `[a0+0x4B2]` in the byte table at `0x1AEBE6`. The stored 4×8
   table has first-axis knots `0,1,2,2`, second-axis knots `1…8`, and
   constant rows of `0`, `1`, `2`, `2` respectively. The byte lookup
   selects the lower bracket, not an interpolated cell. For active codes
   `0`, `1`, and `2`, this produces the same code for every stored
   second-axis column in both files.
3. Runtime conditions can override that result before writing
   `[a0+0x5F0]`, including forced codes `1`, `2`, `3`, and `4`.
   The offset and bias consumers read this shared byte, possibly at
   different times. This is a data-flow link, not proof of synchronous
   execution or of the physical dashboard-mode mapping.

Thus, **if** the transition has completed, no override changes the
lookup result, and the relevant tasks run, internal driver states
`1`, `2`, `3` lead respectively to boost selector codes `2`, `0`,
`1`. Under the stored switches, code `1` permits the fresh offset lookup;
codes `0` and `2` take its decay path. Under those conditions, driver
state `3` (the settled Sport pedal family, in-car Sport+) reaches boost
selector `1`. Overrides can change that result. Boost selector `3` also
selects the Sport-labeled bias curve, but its offset lookup is disabled
by the stored switch.

At `0x802EB290–0x802EB306`, selector codes `1` and `3` select the
XDF's Sport-labeled boost-bias curve, header `0x1AED86`, cells
`0x1AED98`; `2`, `4`, and other values select other curves. Its
interpolated value is multiplied by `[0xD000AC5E]`, shifted right 15,
and saturated; another curve and further calculations follow. At the
XDF's 1500 RPM breakpoint, the raw curve cell is `36045` in Base and
`52429` in CS, interpreted as approximately `1.10` and `1.60` using
the XDF's dimensionless scale. Seven of eight cells differ. This is not
itself a boost-pressure measurement.

The code ranges `0x2C40D2–0x2C43CF`, `0x2D18DE–0x2D1FA7`,
`0x2EAF08–0x2EBD99`, and helper `0x286DF2–0x286E51` are byte-identical
between Base and CS. Flash overlays, missed writers, runtime guards and
live inputs remain limitations. Verify the selector and resulting
pressure with compatible read-only logging before making physical or
vehicle-specific claims.

Separately, internal driver state `3` selects a Sport+-labeled gradient
table, while its settled pedal family is Sport-labeled. Those paths
have their own guards and must not be conflated with boost-selector
code `3`; see the [gradient trace](S55_sport_torque_map_research.md#a-separate-sport-gradient-candidate).
