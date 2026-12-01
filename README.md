# S55 calibration research

Research comparing local S55 DME binaries, especially Base and CS. The
binaries are the source of truth for their contents; third-party XDF names
and units are working interpretations, not proof of live vehicle behavior.
The available files are DKG-labeled and do not match the owner's reported
manual-car calibration; they should not be assumed safe to flash.

## Research

- **Base vs CS:** [comparison and Ghidra traces](research/differences/S55_CS_comparison_research.md),
  [turbo, compressor and ignition charts](research/differences/S55_base_cs_visual_comparison.md),
  and [raw byte diff](research/differences/Base_vs_CS.radiff.txt).
- **Driver modes:** [Sport torque-map research](research/driver-modes/S55_sport_torque_map_research.md),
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
