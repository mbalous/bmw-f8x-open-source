# S55 Base vs CS: calibration slices

These charts compare the two local 4 MiB images, **not vehicle measurements**.
Map names, axis meanings and scales are interpretations from the
[third-party XDF](https://github.com/dmacpro91/BMW-XDFs/blob/54af7a610fc9df0270f4796feb16eceae36a9003/F%20series%20N55%20S55%20N13/00001A841D2801.xdf),
not independently verified physical definitions. The Ghidra traces and
limitations are in the [comparison research](S55_CS_comparison_research.md).
These images are labeled DKG and do not match the owner's reported 6MT
calibration ID; this is not a recommendation to flash either image.

Each dot is a stored knot, plotted using that image's own axes; each line
connects its knots with ideal linear interpolation. This is not a bit-exact
ECU interpolation model. Lines stop at the stored endpoints, not an assertion
about how the ECU handles out-of-range inputs. Overlapping dots and lines can
hide Base beneath CS. Each panel has its own vertical scale.

## Turbo control candidates

![Base and CS turbo control table slices](../figures/S55_comparison_turbo.svg)

The I-factor slices fix the RPM-labeled input; the P candidate fixes flow
at raw `22400` (approximately `194.44 g/s`). The D candidate fixes its first
input at raw `3200` (`400 hPa`), and plots its second input. Both D axes and
its cell unit are labeled hPa in the XDF; their precise physical roles are
not established.

At common knots, Base → CS changes include:

| Candidate | Fixed slice and plotted input | Raw cell | XDF-scaled cell |
|---|---|---:|---:|
| I | `3000 rpm`, `100 hPa` | `2294 → 1148` | `0.03500 → 0.01752` |
| P | `194.44 g/s`, `50 hPa` | `1120 → 1520` | `70 → 95 hPa` |
| D | first `400 hPa`, second `27 hPa` | `1383 → 10240` | `2.701 → 20 hPa` |

These are lookup values, not final wastegate commands. The I path has an
override, scaling and stateful update; the P and D paths are conditional and
their results are subsequently multiplied and saturated.

## Compressor characteristic candidate

![Base and CS compressor characteristic table slices](../figures/S55_comparison_compressor.svg)

The fixed first-axis values are raw `13107`, `16548`, `19988`
and `26214`, converted with the XDF's `raw/8192`. The shaded region is beyond
Base's last flow knot (`51008`, approximately `442.78 g/s`); CS adds a knot
at raw `55360` (`480.56 g/s`). Base alone has a zero-flow knot; CS starts at
raw `3392` (approximately `29.44 g/s`).

Aligning the different flow axes gives 300 common-knot cells: **280 are
unchanged**, and 20 change, all at the highest shared flow knot. For example,
at raw first input `13107` and flow `51008`, the raw cell changes `24477 → 25701`
(`23.903 → 25.099 kW` by the XDF scale). The extra CS knot has no Base
counterpart. The lookup is followed by conditional division and saturation;
the chart is neither measured compressor power nor final controller output.

## Ignition candidates

![Base and CS main and protection ignition table slices](../figures/S55_comparison_ignition.svg)

The main-map panels use the common load-labeled knots `60%`, `120%` and
`170%`. At `3500 rpm` and `60%`, raw `70 → 68` gives `35° → 34°`
under the XDF scale. The protection panel uses the common `170%` knot;
at `500 rpm`, raw `120 → 16` gives `60° → 8°`. The protection map's
other load breakpoints differ between the files, so comparing the same
column index would generally be misleading.

The main lookup can be selected and blended with other maps; the protection
lookup is conditional and occurs before a separate offset gate. Neither graph
establishes the final commanded spark timing or actual engine behavior.

## Reproduce and inspect

With the two matching local binaries present, run from the repository root:

```sh
python3 scripts/render_comparison_charts.py
```

The generator checks both documented SHA-256 hashes, reads table dimensions,
signedness and raw values directly from the binaries, and writes the three
SVGs in `research/figures/`. It does not need the XDF at runtime; its
candidate conversions are recorded in the script. File offsets in this note
are raw offsets; the corresponding Ghidra addresses add `0x80000000`.

Ghidra's lookup helpers at `0x80287752` and `0x80287692` bracket the first
axis from the header and the second from the subsequent array, then pass
both brackets to the interpolation helpers. The inspected interpolation
helpers `0x80287C3E` and `0x80287CC6` index cells as
`first_index * second_axis_count + second_index`, matching the plotted
layout. This confirms the indexing in those paths, not the physical
meanings or every runtime branch. The six map headers now have
`xdf_candidate_*` labels in both local Ghidra programs and in the
[annotation replay script](../../ghidra_scripts/README.md).
