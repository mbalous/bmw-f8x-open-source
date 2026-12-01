# S55 pedal-map tables: Base and CS

These are complete 12x12 **stored breakpoint tables** from `Base.bin` and
`CS.bin`. The four underlying structures are byte-identical between those
files, which are DKG-labeled; the owner's 6MT calibration was not available.

The third-party XDF labels the first axis RPM, the second pedal percentage,
and the cell values percentages. It does **not** establish that the cells
are percentages of actual delivered torque or throttle-plate opening.
`FUN_802d128c` can select or blend these maps, and subsequent calculations
also affect the result. The tables are not complete live pedal-to-torque
curves.

Pedal breakpoints are shown to three decimal places, using raw `* 100/4096`;
cell values use raw `/256`. The table entries below are stored cells, not
interpolated estimates. ECU interpolation and rounding apply between
breakpoints. Comfort is the XDF's label; its exact dashboard association
has not been independently established.

## Interpolated line comparisons

The curves compare the XDF's Comfort-labeled map (used here as the Normal
candidate) with its Sport-labeled map at every stored RPM breakpoint.
Sport+ is shown as a **conditional copy of Sport**, not a separately
verified map. The dashed line therefore overlaps Sport exactly; it cannot
establish that their live responses are equal.

Each curve uses ideal linear interpolation between the actual stored pedal
breakpoints, rescaled with the XDF factors above. The helper
`FUN_80288de6` clamps inputs outside the endpoint breakpoints, so the
Sport-labeled curve remains at its last cell above approximately 94.995%
pedal input. The plots are not a bit-exact ECU emulation: fixed-point
rounding, map blending, other corrections and live operating conditions
can change the result. The vertical axis is **map output**, not verified
delivered torque.

![Interpolated Normal, Sport and conditional Sport+ curves at 400–1500 RPM](../../images/S55_pedal_lines_low.svg)

![Interpolated Normal, Sport and conditional Sport+ curves at 2000–3500 RPM](../../images/S55_pedal_lines_mid.svg)

![Interpolated Normal, Sport and conditional Sport+ curves at 4000–6500 RPM](../../images/S55_pedal_lines_high.svg)

For example, at 3,000 RPM and common pedal inputs:

| Pedal input % | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Comfort-labeled output % | 0.0 | 13.0 | 15.0 | 25.0 | 33.0 | 43.0 | 50.0 | 62.0 | 80.0 | 90.0 | 100.0 |
| Sport-labeled output % | 0.0 | 10.0 | 14.9 | 26.0 | 35.6 | 46.7 | 59.3 | 76.4 | 88.0 | 96.2 | 100.0 |
| Sport+ candidate output % | 0.0 | 10.0 | 14.9 | 26.0 | 35.6 | 46.7 | 59.3 | 76.4 | 88.0 | 96.2 | 100.0 |

## Comfort-labeled map

Header `0x1A9A46`, cells `0x1A9A78`; the take-off map at header `0x1A98F4`
is identical.

![Comfort-labeled pedal map heatmap](../../images/S55_pedal_comfort.svg)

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

![Sport-labeled pedal map heatmap](../../images/S55_pedal_sport.svg)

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

## Sport+: conditional candidate, not independently established

A distinct Sport+ 12x12 pedal map has not been identified. **Only if**
Sport+ uses the Sport-labeled map above without blending or overrides,
the candidate values are as follows. This is a conditional copy of
`0x1A97A2`, not an independently verified Sport+ table or a second map.
The owner's accepted Sport/Sport+ association for the separate 10x6
tables does not itself establish this 12x12 selection.

![Sport+ conditional candidate heatmap; this duplicates the Sport-labeled map](../../images/S55_pedal_sport_plus.svg)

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

## Relationship to the owner's four reference tables

The owner's accepted reference assigns the 10x6 cells at `0x1AC65C` to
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
