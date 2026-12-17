# S55 research scripts

Read-only Python tools for comparing SWFL packages, replaying priority-path
logic, and auditing CSL-to-manual EU6 calibration transfers. None of these
scripts emit flashable firmware.

Run any script directly from the repository root (for example,
`python3 scripts/transfer/review_s55_transfer.py`) or as a module
(`python3 -m scripts.transfer.review_s55_transfer`).

## Layout

### `swfl/` — SWFL mapping and integrity validation

- `compare_s55_swfl.py`: map and compare S55 SWFL segments against XML manifests,
  full-image references, and radiff reports.
- `validate_s55_tail_fields.py`: independently validate stock integrity tail
  fields across all 15 calibration packages.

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

### `active_sound/` — DME DID `0x5FFD` ENET/HSFZ utility

- `s55_did5ffd.py`: read (`--read`), enable (`--enable`, `0x00`), or disable
  (`--disable`, `0x01`) stock S55 DME DID `0x5FFD` over ENET/HSFZ.

## Running tests

Initialize the ECU archive and fetch the pinned S55 files before running the tests:

```sh
git submodule update --init -- bmw-ecu-archive
bash scripts/checkout_s55_xdfs.sh
python3 -m unittest discover -s tests -v
```
