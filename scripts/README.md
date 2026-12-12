# S55 research scripts

Read-only Python tools for comparing SWFL packages, rendering charts, replaying
priority-path logic, and auditing CSL-to-manual EU6 calibration transfers. None
of these scripts emit flashable firmware.

Run any script directly from the repository root (for example,
`python3 scripts/transfer/review_s55_transfer.py`) or as a module
(`python3 -m scripts.transfer.review_s55_transfer`).

## Layout

### `swfl/` — SWFL mapping and integrity validation

- `compare_s55_swfl.py`: map and compare S55 SWFL segments against XML manifests,
  full-image references, and radiff reports.
- `validate_s55_tail_fields.py`: independently validate stock integrity tail
  fields across all 15 calibration packages.

### `charts/` — SVG chart generation

- `render_comparison_charts.py`: render the three Base vs CS comparison SVGs in
  `research/figures/`.
- `render_manual_cs_charts.py`: render the three manual/DKG/CSL comparison SVGs
  in `research/figures/`.

### `priority/` — Priority control path replay and probes

- `replay_s55_priority_tables.py`: replay the traced state decision and
  fixed-point steps on stock SWFLs.
- `compare_s55_priority_variants.py`: compare six EU6 stock variants across the
  priority-table conflict bytes.
- `prove_s55_priority_lookup.py`: exhaustively compare priority lookups and
  one-step state transitions in a bounded model.
- `probe_s55_state3_qemu.py`: verify bounded stock state-3 arithmetic on an
  independent QEMU TriCore (`tc1797`) emulator.

### `transfer/` — CSL manual conversion audit and transfer review

- `audit_s55_manual_csl.py`: inventory the CSL donor and manual controls and
  generate the payload ledger.
- `review_s55_transfer.py`: account for the complete S55 payload and report
  blocked transfers (`--require-ready` exits nonzero while blocked).
- `classify_s55_object_bounds.py`: reconcile mixed calibration object bounds and
  classify the five-way uncatalogued workset.
- `review_s55_dependency_groups.py`: compare stock HG/CSL at common raw inputs
  and record whole-group transfer decisions.

## Running tests

```sh
python3 -m unittest discover -s tests -v
```
