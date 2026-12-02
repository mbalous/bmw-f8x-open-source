# S55 Ghidra annotations

The local `S55_Ghidra.gpr` project contains the imported firmware, so its
database, project archives and raw binaries are excluded from Git. The project
itself is not versioned. This script versions the research names added to both
programs: seventeen functions, thirty-six data labels, the axis-bracket signature,
and six locals. It does not back up other project changes or analysis.
Changes made later in the GUI must also be added to this script to be
versioned; they are not exported automatically.

GitHub Actions compiles the script against Ghidra 11.4.2 and runs headless
checks with a synthetic binary. These checks cover import guards and missing
functions, not annotation replay against the copyrighted firmware.

To reapply the annotations, import your own matching `Base.bin` or `CS.bin`
into Ghidra as TriCore little-endian (`tricore:LE:32:default`), with image base
`0x80000000`, and run analysis. Open the program, add `ghidra_scripts` to the
Ghidra Script Manager's script directories, run `S55ResearchAnnotations.java`,
and save. Repeat for the other program. The script checks the imported file's
SHA-256 metadata, language and image base, and refuses conflicting user-defined
function names or signatures. The import hash does not detect later memory edits.

The `forum_ref` labels reflect the owner's accepted working reference; `xdf_candidate`
labels reflect external map names. Neither establishes live vehicle behavior.
See [the research notes](../research/driver-modes/S55_sport_torque_map_research.md) for limitations.

The existing local project is `/home/mb/s55_bins_stock/S55_Ghidra.gpr`; Ghidra's
headless instance may hold its lock, preventing simultaneous GUI opening.
