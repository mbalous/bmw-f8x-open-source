# S55 Ghidra annotations

The repository includes `ghidra/S55_Ghidra.gpr` and its sibling
`ghidra/S55_Ghidra.rep` database. Save research changes in this project when
possible; a `.gar` is an optional backup, not required to open it.

The project contains `Base.bin` and `CS.bin`,
corresponding to `bmw/510_S55_BG2_EU6_DKG_254.bin` and
`bmw/510_S55_CSL_EU6_DKG_254.bin`. Ghidra stores the original import paths as
metadata; those paths may not exist on another machine and are not needed to
open the saved programs. Use Ghidra 12.2 for the saved project; Ghidra 11.4.2
cannot open its newer-format programs.

The saved import SHA-256 values match those two files, although the original
import paths currently point to `Base.bin` and `CS.bin` in the repository root.
The Competition and GTS images are not in the project. Import hashes identify
the original inputs, not necessarily every current byte in Ghidra's database.

Keeping code and calibration together helps resolve references to tables and
compare variants; it does not prove which paths or values are active in the
car. Both saved full images have DKG calibrations. The project also contains
`Stock260aMapped.hex`, a sparse analysis view of the stock manual EU6
`260a-029.040.254` and program `1a84-029.040.001`, mapped from their XML
ranges without filling gaps. It is not a full image or a vehicle readout.
The standalone `1a84` program package is useful for
checking common code, but its XML maps separate segments with gaps, so a
single contiguous raw import gives incorrect addresses. The
[package comparison](../research/general/S55_vehicle_DME_identifiers.md#base-and-competition-images-and-swfl-packages)
documents the images' mapped and uncovered bytes.

This script replays selected research annotations on matching imports: 28
functions, 45 data labels, 39 trace bookmarks, the axis-bracket signature,
and six locals.
It does not back up other project changes or analysis. Save and version the
project database to retain later GUI changes; they are not exported to this
script automatically.

GitHub Actions compiles the script against Ghidra 12.2, checks import guards
and missing functions with a synthetic binary, and opens copies of both saved
programs. It checks their import hashes against the matching full images and
verifies representative saved annotations, the signature and locals before
replaying the script twice. The repository's saved project is not modified.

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
