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
  - [00001A841D2801-research.md](differences/00001A841D2801-research.md):
    candidate definitions and evidence for the XDF metadata corrections.
  - [s55-manual-csl-evidence/](differences/s55-manual-csl-evidence/README.md):
    structured CSV/JSON evidence grouped into `audit/`, `priority/`, and
    `transfer/`.

## `driver-modes/` — Driver controls and mode selectors

S55 engine-mode names are **Eco** (in-car Comfort/Efficient),
**Comfort** (in-car Sport), and **Sport** (in-car Sport+). See the
[mode cross-reference](driver-modes/S55_sport_torque_map_research.md#driver-facing-behavior-versus-ecu-evidence)
for the distinction between those names, XDF labels, and traced selector codes.

- [S55_sport_torque_map_research.md](driver-modes/S55_sport_torque_map_research.md)
- [S55_shift_selector_research.md](driver-modes/S55_shift_selector_research.md).
- [S55_pedal_map_tables.md](driver-modes/S55_pedal_map_tables.md)
- [S55_boost_offset_research.md](driver-modes/S55_boost_offset_research.md)

## `active_sound/` — Active Sound / DME DID `0x5FFD`

- [S55_BM3_ASD_DID_5FFD_research.md](active_sound/S55_BM3_ASD_DID_5FFD_research.md):
  ENET/HSFZ analysis of two BM3 captures in the private archive,
  traced stock S55 DME DID `0x5FFD` NVRAM/RAM/`CW_SOUND` path, and replication
  instructions.

## `general/` — Firmware identity

- [S55_vehicle_DME_identifiers.md](general/S55_vehicle_DME_identifiers.md):
  stock full-image IDs, SHA-256 hashes, and SWFL package comparisons.
- [S55_XDF_binary_index.md](general/S55_XDF_binary_index.md):
  identifiers and provenance for the paired S55 images.

## Post-flash telemetry

The [100–200 km/h bootmod3 export](driver-modes/telemetry/Stage_0_M4_CS_raw_100-200.csv)
has 1,859 samples over 169.579 s and reports map slot 1 throughout.
The tracked CSV omits an opaque export identifier from the header; the
sample rows are unchanged. Original export SHA-256:
`e049ffe1e736f943584171fc7bbf1e03875468f7e6dc929e62e13cc4d8e1dbf2`.
The filename and map slot do not establish the flashed software/calibration
IDs, version, gearbox, or market. No stock telemetry baseline was used.

- Two logged 100–200 km/h crossings take approximately 9.57 and 9.70 s,
  interpolating the integer-mph channel; these are not GPS times. The five
  100%-pedal segments span 19.562–27.142, 27.792–36.521, 37.090–40.176,
  90.198–96.813, and 97.513–102.752 s, separated within each run by lifts
  and RPM drops consistent with shifts.
- Excluding the first 1.6 s of each segment (246 samples), pre-throttle boost
  was within 0.7 psi of target, HPFP was 2,743–2,959 psi against 2,886 psi,
  and both banks tracked the logged AFR target within 0.21 AFR. The largest
  full-pedal rail dip was 2,458 psi at 27.792 s on pedal reapplication,
  recovering to 2,809 psi by 27.972 s. Both logged component-protection flags
  were inactive at full pedal. Full-pedal coolant and IAT were 97–104 °C and
  20–30 °C, respectively.
- At full pedal, cylinder 3 reached −4.5° at 28.701 s (~5,820 RPM)
  and stayed at −3° or lower through 30.007 s. Cylinder 4 reached −3.8°
  near 6,900–7,000 RPM and −4.2° at 101.177 s (~6,655 RPM). The sole
  logged knock flag was outside the pulls at 111.177 s, during a rapid
  RPM rise after a pedal blip at near-zero boost. Neither the per-cylinder
  correction channels nor the knock flag alone establish the cause.
- At tip-in in both runs, measured manifold boost reached roughly 15–16 psi
  while the logged mixture target was still near stoichiometric. In the
  second run at 91.258 s, the pedal was at 100%, throttle at 46%, logged
  AFR target 14.31 and both banks 14.06–14.10 at 16 psi manifold boost.
  The mixture follows the logged request here; whether the enrichment
  transition and throttle intervention are intentional needs calibration
  context. The torque-limit channel showed `1` at 91.258 and 92.043 s and
  `2048` at 36.066 s; the meanings were not decoded from this log.

This capture does not show a sustained boost or fuel-pressure tracking
failure. It does not validate the mixture strategy, knock margin, or flash
integrity. The enrichment transition and repeated timing corrections warrant
tuner review before further full-load testing.
