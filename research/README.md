# S55 research notes and artifacts

This directory contains calibration comparisons, control-path traces, and
reproducible CSV/JSON evidence.

## `differences/` — Variant comparisons and manual-CSL gap analysis

- **Base vs CS / CSL:**
  - [S55_CS_comparison_research.md](differences/S55_CS_comparison_research.md):
    byte, memory-map, and XDF-guided comparison of Base (`BG2`) vs CS (`CSL`).
  - [S55_CS_lookup_paths_appendix.md](differences/S55_CS_lookup_paths_appendix.md):
    traced lookup paths, runtime qualifications, and raw table layouts.
  - [Base_vs_CS.radiff.txt](differences/Base_vs_CS.radiff.txt): raw diff.
- **Manual EU6 (`260a`) vs CSL (`4911`):**
  - [S55_manual_CS_roadmap.md](differences/S55_manual_CS_roadmap.md):
    gate-by-gate goal checklist and progress tracker (Gates A–F).
  - [S55_manual_CS_gap_analysis.md](differences/S55_manual_CS_gap_analysis.md):
    five-way calibration map, static transfer specification, residual conflicts,
    and build gates (source of truth for transfer readiness).
  - [S55_manual_CS_priority_audit.md](differences/S55_manual_CS_priority_audit.md):
    CSL-first manual conversion audit, priority control path trace, probes, and
    integrity tail-field analysis.
  - [s55-manual-csl-evidence/](differences/s55-manual-csl-evidence/README.md):
    structured CSV/JSON evidence grouped into `audit/`, `priority/`, and
    `transfer/`.

## `driver-modes/` — Driver controls and mode selectors

- [S55_sport_torque_map_research.md](driver-modes/S55_sport_torque_map_research.md)
- [S55_shift_selector_research.md](driver-modes/S55_shift_selector_research.md)
- [S55_pedal_map_tables.md](driver-modes/S55_pedal_map_tables.md)
- [S55_boost_offset_research.md](driver-modes/S55_boost_offset_research.md)

## `general/` — Firmware identity

- [S55_vehicle_DME_identifiers.md](general/S55_vehicle_DME_identifiers.md):
  stock full-image IDs, SHA-256 hashes, and SWFL package comparisons.
