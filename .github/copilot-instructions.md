# S55 research instructions

## Architecture

- The `bmw-ecu-archive/` submodule holds full-image references in `dme_bin/`
  and SWFL packages in `psdzdata/swe/swfl/`. The Python tools
  use the XML-backed mappings in `scripts/swfl/` to compare bytes;
  `scripts/priority/` models traced lookup and control-path behavior, and
  `scripts/transfer/` uses those mappings and models to audit the Manual
  EU6 comparison. See [the script index](../scripts/README.md).
- The saved Ghidra project holds code annotations; Java scripts in
  `ghidra_scripts/` replay selected annotations, run bounded probes, and
  export references. The [evidence index](../research/differences/s55-manual-csl-evidence/README.md)
  identifies which Python scripts and Ghidra exports produce the tracked
  artifacts. The [gap analysis](../research/differences/S55_manual_CS_gap_analysis.md#remaining-closure-sequence)
  is the source of truth for transfer readiness.
- Run `python3 scripts/transfer/review_s55_transfer.py` to regenerate the
  transfer review; add `--require-ready` to exit nonzero while blocked.
  These research tools do not emit flashable firmware.

## Build and validation

From the repository root (CI uses Python 3.12):

```sh
python3 -m unittest discover -s tests -v
PYTHONPATH=tests python3 -m unittest -v test_compare_s55_swfl.CompareSwflTests.test_segment_gaps_use_target_addresses
```

The [CI workflow](workflows/ghidra-annotations.yml) has the exact commands
for the SWFL comparison and for compiling the Java scripts against Ghidra
12.2 with JDK 27. Follow its headless checks on a disposable copy of both
the `.gpr` and `.rep`, not the primary project. Check the expected success
markers and reject script errors even if `analyzeHeadless` exits zero.

## Firmware identity and comparisons

- Identify each image or package by its exact software and calibration IDs,
  versions, gearbox and market before comparing it. The local full images
  are DKG; the stock Base Manual EU6 comparison baseline is `260a`.
- Map SWFL binary segments using their XML source and target addresses;
  account for gaps and descriptor/signature segments. XML manifests use a
  default namespace. Full-image offsets correspond to target addresses minus
  `0x80000000`; package offsets are not interchangeable with them. Reuse
  `scripts/swfl/compare_s55_swfl.py` where applicable.
- Distinguish program bytes from calibration bytes and bytes not covered by
  the packages. Matching identifiers or mapped bytes do not establish the
  full image's origin or the bytes installed on any particular DME.

## Research evidence and documentation

- Distinguish observed bytes and traced code from third-party XDF labels,
  inferred units, live selector behavior and physical effects.
  Record assumptions, evidence and unresolved gaps; matching stored values
  do not prove which runtime paths execute or that a transfer is safe.
- Document research findings as the work progresses. Update and improve
  existing related research documents as new evidence changes or qualifies
  earlier conclusions; preserve provenance and avoid unsupported certainty.

## Reverse-engineering tools

- Prefer local r2ghidra for terminal decompilation, especially large functions
  that time out through Ghidra MCP. The installed plugin supports
  `tricore:LE:32:default`; use `pdgo` for address-correlated C.
- Use this tested read-only invocation, replacing the function address and
  full-image path as needed:

  ```sh
  timeout 90s r2 -q -a tricore -b 32 -m 0x80000000 -e scr.color=0 \
    -c 'pdgss;e r2ghidra.timeout=0;af @ 0x802cb9de;pdgo @ 0x802cb9de;q' \
    bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin
  ```

- Load the plugin before setting its options. A nonzero plugin timeout
  returned `Timeout` almost immediately in this installation; disable it
  and bound execution with external `timeout` instead. The large state
  routine above decompiled in about 21 seconds; see `ghidra_scripts/README.md`.
- Fresh r2 sessions do not inherit Ghidra names, types or register context.
  Expressions such as `*0xff80` need register-context interpretation.
  r2ghidra uses Ghidra's decompiler, so agreement is not independent proof;
  verify important signedness, bit operations and branches against instructions.
  Keep the saved Ghidra project as the primary annotation store.

## Ghidra annotations

- Save research changes in the repository's `bmw-ecu-archive/ghidra/S55_Ghidra.gpr`
  project (including its `.rep` database) whenever it can be opened safely.
  If a lock requires a working copy, preserve it and merge the new work
  into the repository project when possible; an archive is not the primary
  project.
- As functions, variables, locals, labels or globals are identified, rename
  them in the Ghidra project and save the changes. Use names that reflect the
  strength of the evidence; identify unverified interpretations as candidates.
- Preserve existing project work. Keep related research and applicable
  replay-script annotations consistent with saved project changes. Original
  import paths are provenance metadata, not live links; compare import hashes
  to the current binaries rather than assuming stale paths invalidate the
  saved programs.

## Repository tracking

- Keep durable research, evidence, replay tools, and project annotations in
  Git. Track XDF definitions in the BMW-XDFs fork and update the pin in
  `scripts/checkout_s55_xdfs.sh`. Keep research notes here. Preserve XDF line
  endings and provenance. Do not rely on session-only copies for deliverables.
