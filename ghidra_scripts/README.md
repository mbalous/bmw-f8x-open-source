# S55 Ghidra annotations

The repository includes `ghidra/S55_Ghidra.gpr` and its sibling
`ghidra/S55_Ghidra.rep` database. The project contains `Base.bin` and `CS.bin`,
corresponding to `bmw/510_S55_BG2_EU6_DKG_254.bin` and
`bmw/510_S55_CSL_EU6_DKG_254.bin`. Ghidra stores the original import paths as
metadata; those paths may not exist on another machine and are not needed to
open the saved programs. Use Ghidra 12.2 for the saved project; Ghidra 11.4.2
cannot open its newer-format programs.

This script replays selected research names on matching imports: seventeen
functions, thirty-six data labels, the axis-bracket signature, and six locals.
It does not back up other project changes or analysis. Save and version the
project database to retain later GUI changes; they are not exported to this
script automatically.

GitHub Actions compiles the script against Ghidra 12.2, checks import guards
and missing functions with a synthetic binary, and replays annotations twice
on copies of both saved programs. It checks their hashes against the matching
full images and verifies representative annotations, the signature and locals.
The repository's saved project is not modified.

To reapply the annotations, import either matching full image from `bmw/`
into Ghidra as TriCore little-endian (`tricore:LE:32:default`), with image base
`0x80000000`, and run analysis. Open the program, add `ghidra_scripts` to the
Ghidra Script Manager's script directories, run `S55ResearchAnnotations.java`,
and save. Repeat for the other program. The script checks the imported file's
SHA-256 metadata, language and image base, and refuses conflicting user-defined
function names or signatures. The import hash does not detect later memory edits.

The `forum_ref` labels reflect the owner's accepted working reference; `xdf_candidate`
labels reflect external map names. Neither establishes live vehicle behavior.
See [the research notes](../research/driver-modes/S55_sport_torque_map_research.md) for limitations.

Ghidra's headless instance may hold the project lock, preventing simultaneous
GUI opening.
