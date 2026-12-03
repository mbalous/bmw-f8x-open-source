# S55 research instructions

## Firmware identity and comparisons

- Identify each image or package by its exact software and calibration IDs,
  versions, gearbox and market before comparing it. The local full images
  are DKG; the owner's reported manual EU6 calibration is `260a`.
- Map SWFL binary segments using their XML source and target addresses;
  account for gaps and descriptor/signature segments. XML manifests use a
  default namespace. Full-image offsets correspond to target addresses minus
  `0x80000000`; package offsets are not interchangeable with them. Reuse
  `scripts/compare_s55_swfl.py` where applicable.
- Distinguish program bytes from calibration bytes and bytes not covered by
  the packages. Matching identifiers or mapped bytes do not establish the
  full image's origin or the bytes currently installed in the car.

## Research evidence and documentation

- Distinguish observed bytes and traced code from third-party XDF labels,
  inferred units, owner reports, live selector behavior and physical effects.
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
    bmw/510_S55_CSL_EU6_DKG_254.bin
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

- Save research changes in the repository's `ghidra/S55_Ghidra.gpr`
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
  Git. Track updated XDF definitions and notes in this repository under `xdf/`,
  even when also maintaining an upstream fork. Preserve XDF line endings and
  provenance. Do not rely on session-only copies for deliverables.
