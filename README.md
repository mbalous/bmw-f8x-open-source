# S55 calibration research

Research comparing local S55 DME binaries, especially Base and CS. The
binaries are the source of truth for their contents; third-party XDF names
and units are working interpretations, not proof of live vehicle behavior.
The original full images are DKG-labeled. A matching reported manual
calibration is now available as a separate PSdZData package, but neither
it nor the comparison establishes what is currently flashed to the car.

## Research

- **Base vs CS:** [comparison and Ghidra traces](research/differences/S55_CS_comparison_research.md),
  [turbo, compressor and ignition charts](research/differences/S55_base_cs_visual_comparison.md),
  and [raw byte diff](research/differences/Base_vs_CS.radiff.txt).
- **Manual EU6 vs CS:** [three-way comparison and remaining gaps](research/differences/S55_manual_CS_gap_analysis.md)
  and [manual, DKG and CSL charts](research/differences/S55_manual_dkg_csl_charts.md).
- **Driver modes:** [Sport torque-map research](research/driver-modes/S55_sport_torque_map_research.md),
  [shift-selector trace](research/driver-modes/S55_shift_selector_research.md),
  [pedal-map tables and charts](research/driver-modes/S55_pedal_map_tables.md),
  and [boost-offset research](research/driver-modes/S55_boost_offset_research.md).
- **General:** [vehicle and DME identifiers](research/general/S55_vehicle_DME_identifiers.md).

SVG charts are in [`images/`](images/). To regenerate the Base/CS comparison
charts, run `python3 scripts/render_comparison_charts.py` from the repository
root. The script defaults to the matching full images in `bmw/`.

## BMW software packages

The `bmw/swe/swfl/` directory contains one S55 program package,
`00001a84-029.040.001`, and 15 calibration packages, all version
`029.040.254`:

| Package IDs | Description |
|---|---|
| `260a`, `260b` | Base manual and DKG EU6 |
| `260c`, `260d` | Base manual and DKG US |
| `38a8`, `38aa` | Competition manual and DKG EU6 |
| `38ac`, `38ae` | Competition manual and DKG US |
| `38b0`, `38b2` | GTS DKG EU6 and US |
| `4911`, `4913` | CSL-labeled DKG EU6 and US |
| `4a33`, `4a37`, `4a3b` | CSL CN5, BG2 CN6 and Competition CN6, all DKG |

The [gap analysis](research/differences/S55_manual_CS_gap_analysis.md#names-used-in-this-report)
defines readable aliases such as `BG2_HG_EU6` and `CSL_DKG_EU6` alongside
the exact XML labels and SWFL identifiers.

Each package has a `.bin.<version>` payload, an `.xml.<version>` manifest,
and an empty `.bsw.<version>` companion. These packages do not establish the
car's current software or suitability for flashing.

To regenerate the three-way charts from these packages:

```sh
python3 scripts/render_manual_cs_charts.py --packages bmw/swe/swfl
```

The full-image binaries are in [`bmw/`](bmw/). Open
[`S55_Ghidra.gpr`](S55_Ghidra.gpr) alongside its required `S55_Ghidra.rep/`
directory in Ghidra. Its `Base.bin` and `CS.bin` programs correspond to the
BG2 and CSL full images, respectively. The
[Ghidra annotation script](ghidra_scripts/README.md) can replay selected
research names on matching imports.
