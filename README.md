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
charts, place the matching local `Base.bin` and `CS.bin` in the repository
root and run `python3 scripts/render_comparison_charts.py` from that directory.

The firmware and Ghidra project contain copyrighted binary data and are not
stored in Git. The local project remains at the repository root; the
[Ghidra annotation script](ghidra_scripts/README.md) records selected
firmware-free research names for replay on matching imports.
