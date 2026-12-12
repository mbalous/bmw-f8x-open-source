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
breakpoints. Comfort, Sport and Eco are XDF labels; their exact dashboard
associations have not been independently established.

For the driver-facing engine settings, [BMW M](https://www.bmw-m.com/en/topics/magazine-article-pool/how-to-use-m-setup.html)
describes Efficient as the default, with Sport and Sport Plus as the
other choices. The default Efficient setting must not be equated
automatically with the XDF's Comfort label.
BMW's description does not identify any of the ECU's internal codes.

**Question disposition:** stored pedal-map equality is answered; actual
pedal-to-torque equality is not. Internal selection/blending is traced in the
[mode notes](S55_sport_torque_map_research.md#ghidra-and-radare2-lookup-and-selection).
Dashboard association, coding/freshness and downstream altered limiters remain
the required evidence. Preserve `260a` pending the
[manual dependency review](../differences/S55_manual_CS_gap_analysis.md#current-static-transfer-specification);
the separate HG-US reference is not an EU6 calibration.

## Interpolated line comparisons

The curves compare the XDF's Comfort-, Sport- and Eco-labeled maps at
every stored RPM breakpoint. The Eco curve is the non-AT-labeled variant
at `0x1A94FE`; the separate AT-labeled variant is not plotted. These are
map comparisons, not established Normal, Sport and Sport+ responses.

Each curve uses ideal linear interpolation between the actual stored pedal
breakpoints, rescaled with the XDF factors above. The helper
`FUN_80288de6` clamps inputs outside the endpoint breakpoints, so the
Sport-labeled curve remains at its last cell above approximately 94.995%
pedal input. The plots are not a bit-exact ECU emulation: fixed-point
rounding, map blending, other corrections and live operating conditions
can change the result. The vertical axis is **map output**, not verified
delivered torque.

![Interpolated Comfort, Sport and non-AT Eco map curves at 400–1500 RPM](../figures/S55_pedal_lines_low.svg)

![Interpolated Comfort, Sport and non-AT Eco map curves at 2000–3500 RPM](../figures/S55_pedal_lines_mid.svg)

![Interpolated Comfort, Sport and non-AT Eco map curves at 4000–6500 RPM](../figures/S55_pedal_lines_high.svg)

For example, at 3,000 RPM and common pedal inputs:

| Pedal input % | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Comfort-labeled output % | 0.0 | 13.0 | 15.0 | 25.0 | 33.0 | 43.0 | 50.0 | 62.0 | 80.0 | 90.0 | 100.0 |
| Sport-labeled output % | 0.0 | 10.0 | 14.9 | 26.0 | 35.6 | 46.7 | 59.3 | 76.4 | 88.0 | 96.2 | 100.0 |
| Eco-labeled output %, non-AT | 0.0 | 7.1 | 12.0 | 22.0 | 30.0 | 40.0 | 50.0 | 62.0 | 80.0 | 90.0 | 100.0 |
| Eco-labeled output %, AT | 0.0 | 10.0 | 20.0 | 30.0 | 40.0 | 50.0 | 60.0 | 70.0 | 80.0 | 90.0 | 100.0 |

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
`1 -> 2 -> 3 -> 1`, but overrides also exist. **No trace yet proves
which selector code a dashboard button produces**, or identifies
`[a0+0x4B7]` as a live gearbox signal. In particular, Sport+ cannot be
assigned to a specific map from these bytes alone. Later logic compares
the selected result with another input and caps it at raw `0x6400`
before further processing, so even settled map outputs are not complete
pedal-to-throttle or pedal-to-torque curves.

Code `3` also selects a distinct Sport+-labeled **gradient** table
elsewhere; its guarded downstream use is separate from the Sport-labeled
pedal map. This does not establish that the dashboard's Sport+ setting
produces code `3` or that two settings with a shared pedal map feel the
same. See the [gradient trace](S55_sport_torque_map_research.md#a-separate-sport-gradient-candidate).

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
Efficient/manual and `0x1ABF7C` to Sport/Sport+/manual. These are **not**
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
