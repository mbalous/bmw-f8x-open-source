# S55 pedal-map tables: Base, CS and HG-US

The Comfort- and Sport-labeled tables below are complete 12x12 **stored
breakpoint tables**. Their four underlying structures are byte-identical in
`Base.bin`, `CS.bin`, and the supplied `00001A841D2801_original.bin`.
Base and CS are DKG-labeled; the third image is labeled HG-US
(manual, US market). The four Eco-labeled structures discussed below
are also identical across these three files. The HG-US file from the
supplied BMW-XDFs folder has SHA-256
`54833b9029b46fdccb0985aef7d55166635510c63e00567f672db1fc80f99786`.

The third-party XDF labels the first axis RPM, the second pedal percentage,
and the cell values percentages. It does **not** establish that the cells
are percentages of actual delivered torque or throttle-plate opening.
`FUN_802d128c` can select or blend these maps, and subsequent calculations
also affect the result. The tables are not complete live pedal-to-torque
curves.

Pedal breakpoints are shown to three decimal places, using raw `* 100/4096`;
cell values use raw `/256`. The table entries below are stored cells, not
interpolated estimates. ECU interpolation and rounding apply between
breakpoints. For these pedal-map families use the
[S55 engine-mode names](S55_sport_torque_map_research.md#driver-facing-behavior-versus-ecu-evidence):
**Eco** (in-car Comfort, also called Efficient), **Comfort** (in-car
Sport), and **Sport** (in-car Sport+). In particular, the Comfort-labeled
pedal family is the middle mode, not the default.

**Question disposition:** stored pedal-map equality is answered; actual
pedal-to-torque equality is not. Internal selection/blending is traced in the
[mode notes](S55_sport_torque_map_research.md#ghidra-and-radare2-lookup-and-selection).
Live selector behavior, coding/freshness and downstream altered limiters
still need verification. Preserve `260a` pending the
[manual dependency review](../differences/S55_manual_CS_gap_analysis.md#current-static-transfer-specification);
the separate HG-US reference is not an EU6 calibration.

## Interpolated line comparisons

The curves compare the XDF's Comfort-, Sport- and Eco-labeled maps at
every stored RPM breakpoint. The Eco curve is the non-AT-labeled variant
at `0x1A94FE`; the separate AT-labeled variant is not plotted. These are
stored map comparisons, not measured driver-mode responses.

Each curve uses ideal linear interpolation between the actual stored pedal
breakpoints, rescaled with the XDF factors above. The helper
`FUN_80288de6` clamps inputs outside the endpoint breakpoints, so the
Sport-labeled curve remains at its last cell above approximately 94.995%
pedal input. The plots are not a bit-exact ECU emulation: fixed-point
rounding, map blending, other corrections and live operating conditions
can change the result. The vertical axis is **map output**, not verified
delivered torque.

For example, at 3,000 RPM and common pedal inputs:

| Pedal input % | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Comfort-labeled output % | 0.0 | 13.0 | 15.0 | 25.0 | 33.0 | 43.0 | 50.0 | 62.0 | 80.0 | 90.0 | 100.0 |
| Sport-labeled output % | 0.0 | 10.0 | 14.9 | 26.0 | 35.6 | 46.7 | 59.3 | 76.4 | 88.0 | 96.2 | 100.0 |
| Eco-labeled output %, non-AT | 0.0 | 7.1 | 12.0 | 22.0 | 30.0 | 40.0 | 50.0 | 62.0 | 80.0 | 90.0 | 100.0 |
| Eco-labeled output %, AT | 0.0 | 10.0 | 20.0 | 30.0 | 40.0 | 50.0 | 60.0 | 70.0 | 80.0 | 90.0 | 100.0 |

## Post-flash Eco / Comfort / Sport log comparison

Source: [Eco / Comfort / Sport bootmod3 export](telemetry/Stage_0_M4_CS_raw_eco_comfort_sport.csv)
(1,886 samples, median interval 0.099 s). The tracked CSV omits an opaque
export identifier from the header; the sample rows are unchanged.
Original export SHA-256:
`69ed5ae40b1142939ea2d028c65251210f76964709437d02466cc2a18f42755f`.
Mode labels below use S55 names for the driver's reported order, not an
ECU channel: Eco (Comfort/Efficient), Comfort (Sport), and Sport (Sport+).
The map slot stays at `1`; the export does not identify the flashed software
or calibration IDs/version, gearbox type, market, or active selector. The
median RPM/mph ratios (53.4–53.6) are consistent with one gear across the
eight 100%-pedal segments.

The matched comparison uses the first upward RPM crossing in each
100%-pedal segment, linearly interpolating between adjacent samples. Peak
manifold boost is over each full segment, which can differ in length.

| Reported mode | 100% pedal, s | 3,300–3,800 RPM, s | Boost target at 3,800 RPM, psi | Throttle at 3,800 RPM, % | Peak manifold boost, psi |
|---|---:|---:|---:|---:|---:|
| Eco | 4.519–7.228 | 1.20 | 16.20 | 75 | 16.8 |
| Comfort | 33.133–35.932 | 1.24 | 15.80 | 73 | 16.3 |
| Sport | 52.141–56.147 | 1.20 | 15.66 | 58 | 17.1 |
| Eco | 75.995–80.076 | 1.21 | 15.39 | 73 | 15.5 |
| Comfort | 92.425–94.644 | 1.14 | 15.60 | 57 | 17.1 |
| Sport | 124.648–127.187 | 1.20 | 15.56 | 71 | 16.4 |
| Eco | 139.627–141.937 | 1.22 | 14.97 | 73 | 15.1 |
| Comfort | 158.065–159.855 | 1.17 | 15.00 | 74 | 15.4 |

All eight logged clutch torque targets reached 600 Nm by the second
100%-pedal sample. At 3,800 RPM, the torque target was 600 Nm in all
eight and logged load targets were 178.5–181.6%. Neither boost target nor
acceleration showed a repeatable Eco < Comfort < Sport ordering. The
largest pre-throttle overshoots were on the first Sport run (+3.1 psi,
38% throttle at 53.341 s) and the second Comfort run (+2.9 psi, 33%
throttle at 93.445 s), not on both Sport runs. The other Sport and Comfort
runs did not repeat that combination. Pedal history and starting
conditions varied, so time from the first 100%-pedal sample is not a
controlled measure of spool response.

The driver reported that Eco felt less abrupt when flooring the pedal.
Interpolating the first upward crossings of 300 and 550 Nm in the
logged *actual* clutch-torque channel (including the five samples before
each full-pedal segment) gives 0.60–0.63 s for Eco,
0.57–0.61 s for Comfort, and 0.51–0.56 s for Sport. This is consistent
with a sharper Sport tip-in despite the common final torque request.
The channel is an ECU torque estimate, not a measured torque signal.
The small run count, roughly 0.1 s sampling, and unequal starting pedal
positions and pedal ramps prevent attributing the difference to mode alone.
Interpolating the pedal's 90% crossing and the 590 Nm *requested*
clutch-torque crossing puts the latter about 0.10–0.11 s after the pedal
crossing in Eco and within 0.02 s of the pedal crossing in Sport
(including one slightly earlier interpolated crossing). This
compares different signals at arbitrary thresholds. A different static
map can move the requested-torque crossing without a filter; this is
not a measured Eco time constant or pure delay.

The common full-pedal request is consistent with the stored curves
converging at 100% pedal, but does not demonstrate which curves or
[boost branches](S55_boost_offset_research.md#connecting-the-driver-selector-and-boost-candidates)
executed. In all eight runs, the logged AFR target was still about
14.6 at 3,800 RPM. The two 17.1 psi manifold peaks occurred at targets
of 14.68–14.69 AFR. No knock flag occurred at 100% pedal. The initial
enrichment schedule therefore remains a calibration-review item across
the reported modes, as in the [100–200 log](../README.md#post-flash-telemetry-stage_0_m4_cs_raw_100-200csv).

Matched, steady part-pedal holds and controlled pedal steps at the same
gear and starting RPM on a dyno would address a different question:
pedal-to-request shape and transient response. Read the actual mode or
internal selector and pedal-blend state to test the static mapping.
Compare the mapped demand and downstream request at a higher sample
rate, using more than one step size, to distinguish a static remap
from time-based shaping. The traced Sport+-labeled gradient branch is
a dynamic candidate, not an identified Eco-only filter.

## What Ghidra establishes about selection

The following trace uses Ghidra's `tricore:LE:32:default` analysis of
`Base.bin` at image base `0x80000000`. The relevant selector and lookup
code, pedal-map structures and blend-target table are byte-identical in
CS and the supplied HG-US image. This is not a claim that the complete
calibrations match. File offsets below omit the image base.

`FUN_802d18de` translates internal selector `[a0+0x485]` to a pending
index and uses `FUN_80288138` to read signed entries in the small
two-column table at `0x1A9B98`. Each entry directs a blend weight to
zero (`0`), full scale (`1`), or leaves its target unchanged (`-1`).
The table has row breakpoints `0, 1, 2, 2`, column breakpoints `0, 1`,
and signed rows `(0, 0), (1, 0), (-1, 1), (-1, 1)`. After the weights
settle, `FUN_802d128c` selects these map families:

| Internal selector | Pending index | `0x1A9B98` entries | Settled map family |
|---:|---:|---|---|
| 1 | 2 | `-1, 1` | Eco-labeled |
| 2 | 0 | `0, 0` | Comfort-labeled |
| 3 | 1 | `1, 0` | Sport-labeled |

The entries are listed in table-column order: the first controls
Comfort versus Sport, the second controls that pair versus Eco. The
`-1` preserves the first target; the full Eco weight makes it irrelevant
to the settled output. Transitions can blend families; this table does
not describe transient behavior.

Eco itself has two pairs. When `[a0+0x4B7]` is zero, the lookup uses
take-off `0x1A93AC` and ordinary `0x1A94FE`; otherwise it uses the
XDF's AT-labeled `0x1A9108` and `0x1A925A`. Within each pair, the
entire take-off and ordinary structures match in all three images, so
their take-off blend cannot change these stock map outputs. The same
holds for the Comfort and Sport pairs.

Selector `1` initializes from flash, and a conditional path cycles
`1 -> 2 -> 3 -> 1`, but overrides also exist. The settled families agree
with the documented mode order. The trace does not verify live button-to-code
behavior or identify `[a0+0x4B7]` as a live gearbox signal. Later logic compares
the selected result with another input and caps it at raw `0x6400`
before further processing, so even settled map outputs are not complete
pedal-to-throttle or pedal-to-torque curves.

Code `3` also selects a distinct XDF Sport+-labeled **gradient** table
elsewhere. Its guarded downstream use is separate from the Sport-labeled
pedal family for S55 Sport (in-car Sport+). See the
[gradient trace](S55_sport_torque_map_research.md#a-separate-sport-gradient-candidate).

The initial value at `0x1AE825` is `1` in all three images. However,
the fixed override value at `0x1AE824` is `1` in Base/CS and `2` in
HG-US. The switch at `0x1AE823` is `0` in all three, selecting the
runtime-derived source when stored flash values are used. An overlay or
changed switch could make the differing fixed value relevant.

## Comfort-labeled map

Header `0x1A9A46`, cells `0x1A9A78`; the take-off map at header `0x1A98F4`
is identical.

| RPM \ pedal % | 0.000 | 5.005 | 10.010 | 19.995 | 30.005 | 39.990 | 50.000 | 60.010 | 69.995 | 80.005 | 89.990 | 100.000 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 400 | 0 | 15 | 30 | 45 | 55 | 65 | 75 | 85 | 90 | 98 | 99 | 100 |
| 500 | 0 | 15 | 30 | 40 | 50 | 60 | 75 | 85 | 95 | 98 | 99 | 100 |
| 900 | 0 | 5 | 10 | 30 | 40 | 50 | 65 | 75 | 85 | 90 | 99 | 100 |
| 1500 | 0 | 5 | 10 | 20 | 33 | 41 | 51 | 58 | 70 | 80 | 90 | 100 |
| 2000 | 0 | 5 | 10 | 12 | 22 | 30 | 40 | 50 | 62 | 80 | 90 | 100 |
| 2500 | 0 | 5 | 10 | 15 | 25 | 30 | 43 | 50 | 62 | 80 | 90 | 100 |
| 3000 | 0 | 5 | 13 | 15 | 25 | 33 | 43 | 50 | 62 | 80 | 90 | 100 |
| 3500 | 0 | 5 | 13 | 15 | 25 | 33 | 43 | 50 | 62 | 80 | 90 | 100 |
| 4000 | 0 | 5 | 13 | 18 | 28 | 36 | 45 | 53 | 65 | 80 | 90 | 100 |
| 4500 | 0 | 5 | 13 | 18 | 28 | 36 | 46 | 60 | 72 | 87 | 95 | 100 |
| 5500 | 0 | 5 | 13 | 18 | 28 | 36 | 46 | 63 | 75 | 90 | 95 | 100 |
| 6500 | 0 | 5 | 13 | 18 | 28 | 36 | 46 | 63 | 75 | 90 | 95 | 100 |

## Sport-labeled map

Header `0x1A97A2`, cells `0x1A97D4`; the take-off map at header `0x1A9650`
is identical. The last stored pedal breakpoint is approximately 95%, not
100%.

| RPM \ pedal % | 0.000 | 5.005 | 10.010 | 17.993 | 25.000 | 35.010 | 43.994 | 53.003 | 62.012 | 71.997 | 82.007 | 94.995 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 400 | 0 | 15 | 30 | 45 | 55 | 65 | 75 | 85 | 90 | 98 | 99 | 100 |
| 500 | 0 | 15 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 98 | 99 | 100 |
| 900 | 0 | 5 | 10 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 99 | 100 |
| 1500 | 0 | 5 | 10 | 20 | 33 | 41 | 51 | 58 | 70 | 80 | 90 | 100 |
| 2000 | 0 | 5 | 10 | 12 | 22 | 30 | 40 | 50 | 62 | 80 | 90 | 100 |
| 2500 | 0 | 5 | 10 | 12 | 22 | 30 | 40 | 50 | 62 | 80 | 90 | 100 |
| 3000 | 0 | 5 | 10 | 12 | 22 | 30 | 40 | 50 | 62 | 80 | 90 | 100 |
| 3500 | 0 | 5 | 10 | 12 | 22 | 30 | 40 | 50 | 62 | 80 | 90 | 100 |
| 4000 | 0 | 5 | 10 | 15 | 25 | 33 | 43 | 53 | 65 | 80 | 90 | 100 |
| 4500 | 0 | 5 | 10 | 15 | 25 | 33 | 43 | 60 | 72 | 87 | 95 | 100 |
| 5500 | 0 | 5 | 10 | 18 | 28 | 36 | 46 | 63 | 75 | 90 | 95 | 100 |
| 6500 | 0 | 5 | 10 | 18 | 28 | 36 | 46 | 63 | 75 | 90 | 95 | 100 |

## Relationship to the forum reference tables

The [forum reference](S55_sport_torque_map_research.md#driver-facing-behavior-versus-ecu-evidence)
assigns the 10x6 cells at `0x1AC65C` to
Efficient/manual and `0x1ABF7C` to Sport/Sport+/manual, using in-car
names. These are **not**
the 12x12 RPM/pedal maps above. Their first axis has raw values
`0, 30, 100, 200, 400, 600, 900, 1200, 1600, 2400`; it is not established
as RPM. Both structures have the same second-axis raw values
`0, 819, 1638, 2458, 3277, 4096` and the same cell row
`0, 5120, 10240, 15360, 20480, 25600` at every first-axis breakpoint.
Under the hypothesized percent scales, those correspond approximately to
inputs `0, 20, 40, 60, 80, 100%` and outputs
`0, 20, 40, 60, 80, 100%`. Their physical inputs and outputs are not
independently established.

See [the full Sport/torque investigation](S55_sport_torque_map_research.md)
for the code paths, selector qualifications, related Base/CS differences,
and sources.
