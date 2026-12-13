# S55 Manual CSL EU6 — Goal & Progress Tracker

Tracking completion of the six build gates for a Manual CSL EU6 calibration
(`260a-029.040.254` Base Manual EU6 foundation + `4911-029.040.254` CSL DKG EU6
engine donor on common program `1a84-029.040.001`).

**Current status:** `transfer_allowlist: []` (retain `260a` for all builds).
- **Completed offline:** Gate A (Object Inventory), Gate D (Offline Dependency-Group Review)
- **Open offline:** Gate B (Active Manual Path), Gate C (Integrity & Packaging), Gate E (Candidate Spec)
- **Open release:** Gate F (Bench / Vehicle / EU6 Validation)

---

## Gate A — Build the Object Inventory (`Closed`)

- [x] Reconcile all 3,153 uncatalogued candidate bytes (`0` unresolved: `2,904` code-bounded, `248` standalone direct-read-only, `1` integrity byte `0x801B7C54`).
- [x] Audit all 248 `direct-read-only` bytes (149 constant-address + 10 directory/descriptor scalar sites) to rule out hidden enclosing arrays/tables.
- [x] Pin object bounds and `1a84` program anchors in `scripts/transfer/classify_s55_object_bounds.py` and `s55-manual-csl-evidence/transfer/uncatalogued-object-classification.csv`.
- [x] Save identified lookup/cache helpers in `bmw-ecu-archive/ghidra/S55_Ghidra.gpr` (`/CS.bin`).

## Gate D — Offline Functional Dependency-Group Review (`Offline Complete`)

- [x] **Group 1 — Cooling (`[0x8018AFAE, 0x8018AFC0)`):** First offline candidate; OS mode-gate mutual exclusion proved between normal cooling (`0x8036C582 -> 0x8025D13C`) and alternate fixed-`11000` writer (`0x8036C562 -> 0x80283362`), plus startup seeder (`0x8036C104 -> 0x80234532`) and normal `D000C59B` consumers (`0x8022C402`, `0x802429D6`). Retain `260a` pending Gate F thermal/EU6 validation.
- [x] **Group 2 — Boost / Compressor / PID (`blocked`):** Traced `0x801A2310` (`0 -> 1`, `1000 -> 2000`) -> `[a0-7528]` into both boost mode/compressor lookup (`0x802EB280`) and PID ratio scaling (`0x802EC844..7C`), coupled to `0x801AFA84` and P/I/D (`0x801AF1DC`, `0x801AF292`, `0x801AF8A4`). Remains blocked pending Gate F wastegate/dyno validation.
- [x] **Group 3 — Torque Request / Load / Limiting (`retain-260a`):** Retain all 6 mixed objects. Proved `[a0-0x17CC]` has a single writer (`0x802FCB1A`) and `0x801A7BEE`/`0x801A7D02` (`5500 -> 6500`) feed `[a0-6108] -> [a0-6110]/[a0-6106]` primary torque ceiling.
- [x] **Group 4 — Ignition / Knock / Protection (`retain-260a`):** Confirmed `0x801B3E76` (`120 -> 16`) and `0x801B3D70` store unconditionally before the cleared `0x801B2F7C` gate (`0` in both stocks).
- [x] **Group 5 — Start Fueling / Catalyst / OBD (`retain-260a`):** Traced `0x801A1A80` (`2535 -> 7605`, sole reader `0x802C372A`), `0x801849D4` (`200 -> 75`, `0x8024E2A8` -> `D000B5B6` + 4 OBD/catalyst readers), and all 23 `D0000A74` references (including six monitor channels `0x80304168..0x80306258`).
- [x] Pin all Gate D anchors and `scheduler_partition` proof in `scripts/transfer/review_s55_dependency_groups.py`, `dependency-group-review.json`, and `bmw-ecu-archive/ghidra/S55_Ghidra.gpr`.

---

## Gate B — Recover Active Manual Path & Bounded Model (`Open`)

- [ ] Trace special coding / variant-coding path affecting manual shift/mode selection.
- [ ] Trace the `D0003BAA` producer and its update conditions.
- [ ] Trace nonzero context-pointer setup for `dynamic_step_factor` (`0x801A74D2` bits 0/1/2).
- [ ] Resolve cross-task freshness for `[a0-3233]` and `[a0-0x17CC]`.
- [ ] Compose the full state-3 lookup, reset, integration, and delayed-feedback slices into a verified bounded replay model.

## Gate C — Separate Stock Integrity from Packaging (`Open`)

- [ ] Trace runtime verifier roles for both stock tail fields (`[0x801BB6A4, 0x801BB6A8)` and companion integrity words).
- [ ] Trace bulk-check record verification and distinguish it from the signed XML descriptor (`[0x801FFD00, 0x80200000)`).
- [ ] Document DME acceptance requirements, authorized packaging/flashing route, and verified recovery procedure (do not transplant descriptors).

## Gate E — Review Candidate Specification Before Building (`Open`)

- [ ] Pin exact baseline (`260a`) and donor (`4911`) SHA-256 hashes and XML target spans in a formal candidate spec.
- [ ] Define an explicit, whole-object `transfer_allowlist` (starting with Cooling `[0x8018AFAE, 0x8018AFC0)` as the first reviewable candidate once B/C prerequisites are satisfied).
- [ ] Verify the candidate diff has zero unknown/partial objects, zero unaccounted bytes, and zero implicit changes to manual or protection dependencies.
- [ ] Document explicitly which CSL behaviors remain out of scope or blocked (do not label an incomplete subset "CSL equivalent").

## Gate F — Pre-Release Validation (`Open — Release Gate`)

- [ ] Confirm target vehicle hardware, fuel, clutch/drivetrain, cooling, and aftertreatment match the intended test scope.
- [ ] Run qualified bench/HIL and controlled measurements comparing stock `260a` vs candidate across steady state, manual shifts, cold start, faults, and fallback.
- [ ] Verify thermal margins (cooling candidate), knock/spark margins (if ignition is ever reopened), and wastegate/boost stability (if boost is ever reopened).
- [ ] Verify EU6 emissions compliance and OBD monitor readiness independently.
- [ ] Verify clean rollback/recovery to stock `260a` using the authorized route from Gate C.

---

## Key References

- [Gap analysis and build gates](S55_manual_CS_gap_analysis.md)
- [Priority audit (historical CSL-first trace)](S55_manual_CS_priority_audit.md)
- [Evidence ledgers](s55-manual-csl-evidence/README.md)
- Reproduce & verify: `python3 -m unittest discover -s tests`
