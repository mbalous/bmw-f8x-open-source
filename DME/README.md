# S55 calibration research

**CSL Manual EU6 target: CSL engine behavior with `260a` manual transmission
behavior. Zero transfers are approved yet.** The [gap analysis and build gates](research/differences/S55_manual_CS_gap_analysis.md#remaining-closure-sequence)
are the source of truth for what is missing. Start with the
[six mixed spans](research/differences/S55_manual_CS_gap_analysis.md#mixed-calibration-storage-bounds-closed)
whose bounds are traced but whose transfer dependencies are still open.
`python3 scripts/transfer/review_s55_transfer.py` regenerates the evidence;
`--require-ready` returns nonzero while blocked. Neither emits firmware.

## Checkout

Use a Git version with SHA-256 support and credentials that can read the
private ECU archive:

```sh
git clone --recurse-submodules https://github.com/mbalous/s55-research.git
cd s55-research/DME
bash scripts/checkout_s55_xdfs.sh
```

Previous SHA-1 checkouts must be recloned, not pulled. If an existing
SHA-256 checkout lacks the archive, or the pin changes, run
`git submodule update --init --recursive` from the repository root.
When updating from the old layout, move any existing root-level `BMW-XDFs/`
checkout into `DME/` before running the checkout script to reuse it.

Run the DME tools and examples below from `DME/`.

The XDF checkout uses a pinned commit from the public
[BMW-XDFs fork](https://github.com/mbalous/BMW-XDFs). The script fetches one
commit and checks out only the S55 definitions and their companion binaries from
the fork's mixed N55/S55/N13 folder. The fork uses SHA-1, so it is checked out
separately from this SHA-256 repository. To adopt an XDF update, commit it in
the fork, update `revision` in `scripts/checkout_s55_xdfs.sh`, and rerun the script.

## DME layout

- [`bmw-ecu-archive/`](bmw-ecu-archive/): private submodule with full images in
  `dme_bin/`, software packages in `psdzdata/`, and the saved Ghidra project
  in `ghidra/`.
- [`ghidra_scripts/`](ghidra_scripts/): annotation, probe, and reference-export
  scripts ([guide](ghidra_scripts/README.md)).
- [`emulation/`](emulation/README.md): QEMU TC1797 board and MEVD17.2.G
  application-startup smoke check.
- [`research/`](research/): research notes ([index](research/README.md)) and
  [structured evidence](research/differences/s55-manual-csl-evidence/README.md).
- [`scripts/`](scripts/): Python analysis tools
  ([index](scripts/README.md)); [`tests/`](tests/): unit tests.
- `BMW-XDFs/F series N55 S55 N13/`: locally checked-out S55 definitions and
  companion binaries. The [binary index](research/general/S55_XDF_binary_index.md)
  identifies the paired images (all US manual; `MapSwitchBase` images are modified).

## Research

- **Base vs CSL:** [byte and code comparison](research/differences/S55_CS_comparison_research.md),
  [lookup-path appendix](research/differences/S55_CS_lookup_paths_appendix.md),
  and [raw diff](research/differences/Base_vs_CS.radiff.txt).
- **Manual EU6 vs CSL:** [gap analysis and build gates](research/differences/S55_manual_CS_gap_analysis.md),
  [priority control path and conversion audit](research/differences/S55_manual_CS_priority_audit.md),
  and [evidence index](research/differences/s55-manual-csl-evidence/README.md).
- **Driver controls:** [mode/torque](research/driver-modes/S55_sport_torque_map_research.md),
  [shift](research/driver-modes/S55_shift_selector_research.md),
  [pedal maps](research/driver-modes/S55_pedal_map_tables.md), and
  [boost offset](research/driver-modes/S55_boost_offset_research.md).
- **Firmware identity:** [stock image IDs and package comparison](research/general/S55_vehicle_DME_identifiers.md).

## BMW software packages

The `bmw-ecu-archive/psdzdata/swe/swfl/` directory contains one S55 program package,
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

In the archive, open `ghidra/S55_Ghidra.gpr` alongside its required
`ghidra/S55_Ghidra.rep/` directory in Ghidra 12.2. Its `Base.bin` and
`CS.bin` programs correspond to the BG2 and CSL full images in `dme_bin/`. The
[Ghidra annotation script](ghidra_scripts/README.md) can replay selected
research names on matching imports. Commit changes to the saved project in
the archive first, push that commit, then update the submodule pin here.

GitHub Actions checks annotation replay on copies of the saved programs,
runs the Python tests, and validates the SWFL mappings and image comparisons.
It reads the private archive via the `BMW_ECU_ARCHIVE_SSH_KEY` repository
secret, which must correspond to an archive deploy key without write access.
