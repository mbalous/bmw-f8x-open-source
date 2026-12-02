# S55 Base manual, Base DKG and CSL DKG: calibration charts

These are **stored calibration values, not vehicle measurements**. The
packages are EU6 `260a` (Base manual), `260b` (Base DKG), and `4911`
(CSL DKG, XML label `CSL`), referred to as `BG2_HG_EU6`,
`BG2_DKG_EU6` and `CSL_DKG_EU6` in the
[gap analysis](S55_manual_CS_gap_analysis.md#names-used-in-this-report).
The car's live software and active paths
have not been independently established. XDF names and units are
working interpretations, not confirmed physical definitions.

## Turbo control candidates

![Manual, DKG and CSL turbo lookup slices](../figures/S55_manual_dkg_csl_turbo.svg)

The two Base packages contain identical structures for these selected
tables; their lines therefore overlap. The CSL structures differ. Each
series uses its own stored axis knots; points are stored values and
lines are straight connections, not a bit-exact ECU interpolation.
Conditional lookup results are not final wastegate commands.

## Ignition candidates

![Manual, DKG and CSL ignition lookup slices](../figures/S55_manual_dkg_csl_ignition.svg)

Both Base packages again have identical structures for these selected
maps. The protection panel fixes the common raw load knot `17000`;
other load breakpoints differ between the Base and CSL structures.
These lookup slices are not final commanded spark timing.

## Shift-related table candidate

![Manual, DKG and CSL shift-related stored cells](../figures/S55_manual_dkg_csl_shift.svg)

The first table labeled “Rev match - 1” by the XDF has 180 stored byte
cells. The manual package has 180 zeros; DKG and CSL have the same 102
ones and 78 zeros. Raw axis values and the repeated `8` knot are shown
as stored. Neither their physical meanings nor the XDF's rev-match label
are confirmed; the [conditional code trace](../driver-modes/S55_shift_selector_research.md)
describes the unresolved selectors and guards.

## Reproduce

With the matching local package binaries and XMLs present, run from
the repository root:

```sh
python3 scripts/render_manual_cs_charts.py
```

The generator checks the three package hashes and XML target mappings,
renders the selected mapped spans and writes SVGs to `research/figures/`.
Use `--packages` and `--output-dir` to select other existing directories.
Firmware is neither reconstructed nor written. For the broader evidence
and preservation boundaries, see the [gap analysis](S55_manual_CS_gap_analysis.md).
