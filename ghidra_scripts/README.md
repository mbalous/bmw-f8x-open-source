# S55 Ghidra annotations

The repository includes `bmw-ecu-archive/ghidra/S55_Ghidra.gpr` and its sibling
`bmw-ecu-archive/ghidra/S55_Ghidra.rep` database. Save research changes in this project when
possible; a `.gar` is an optional backup, not required to open it.

The project contains `Base.bin` and `CS.bin`,
corresponding to `bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin` and
`bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin`. Ghidra stores the original import paths as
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

This script replays selected research annotations on matching imports: 48
functions, 86 label entries, 74 priority trace bookmark entries, five axis research
bookmarks, the axis-bracket signature,
two lookup/interpolation signatures, three data structures, and eight locals.
`S55PriorityTable6x10` describes all eight 144-byte priority objects;
`S55TableHeader` keeps the shared lookup's variable dimensions explicit.
`S55AxisBracket` describes the count, index and 16-bit interpolation fraction
passed on the stack. The two committed bracket locals preserve their axis
roles. The helper signatures preserve the observed TriCore argument and return
registers; the returned value is a sign-extended 16-bit interpolation result.
These types describe storage and code roles, not physical units or live behavior.
The index annotations distinguish ratio buckets, negative sentinels and
conditional masking from unverified physical gear positions; see the
[manual-index findings](../research/differences/S55_manual_CS_priority_audit.md#manual-index-reachability-conditional-code-paths-not-gear-labels).
The selector/enable annotations record the stock parity simplification,
manual request mask, reset-priority latch and separate RAM type dependency;
they do not identify a physical signal or demonstrate live manual activation.
The type-reclassification annotations record the debounced zero test,
indexed status gates and later override that need not update the mirrored
type flags.
The table-input annotation also records the conditional forced-index path;
the ten state-1 conflict bytes are low halves of signed cells, seven of
which have different manual and CSL high bytes.
The signed-axis family and request-threshold annotations likewise describe
conditional dataflow, not verified units or scheduler ordering.
It does not back up other project changes or analysis. Save and version the
project database to retain later GUI changes; they are not exported to this
script automatically.

GitHub Actions compiles the script against Ghidra 12.2, checks import guards
and missing functions with a synthetic binary, and opens copies of both saved
programs. It checks their import hashes against the matching full images and
verifies representative saved annotations, the signature and locals before
replaying the script twice. The repository's saved project is not modified.

To reapply the annotations, import either matching full image from `bmw-ecu-archive/dme_bin/`
into Ghidra as TriCore little-endian (`tricore:LE:32:default`), with image base
`0x80000000`, and run analysis. Open the program, add `ghidra_scripts` to the
Ghidra Script Manager's script directories, run `S55ResearchAnnotations.java`,
and save. Repeat for the other program. The script checks the imported file's
SHA-256 metadata, language and image base, and refuses conflicting user-defined
function names or signatures. The import hash does not detect later memory edits.

The `forum_ref` labels reflect forum hypotheses; `xdf_candidate`
labels reflect external map names. Neither establishes live vehicle behavior.
See [the research notes](../research/driver-modes/S55_sport_torque_map_research.md) for limitations.

Ghidra's headless instance may hold the project lock, preventing simultaneous
GUI opening.

## Terminal cross-check with r2ghidra

The local radare2 `6.2.7` build with r2ghidra supports
`tricore:LE:32:default`. On the stock CSL DKG EU6 full image, fresh
function analysis and decompilation of `0x802CB9DE` (12,676 bytes)
completed in approximately 20.6 seconds and produced 1,931 output lines,
including the return at `0x802CEB60`. The small lookup at `0x80288208`
and index normalizer at `0x802EA1E6` also decompiled. The large routine
had previously timed out through the Ghidra MCP decompilation endpoint;
this is an interface/workflow comparison, not a controlled comparison
of decompiler engines or correctness.

```sh
timeout 90s r2 -q -a tricore -b 32 -m 0x80000000 -e scr.color=0 \
  -c 'pdgss;e r2ghidra.timeout=0;af @ 0x802cb9de;pdgo @ 0x802cb9de;q' \
  bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin
```

In this installation, setting the plugin timeout to `60` after loading it
returned `Timeout` almost immediately; the successful run disabled that
plugin setting and used the external timeout above. Fresh r2 sessions do
not inherit saved Ghidra names, types or register context: this output
renders the application base as `*0xff80` and still has imperfect helper
signatures. Use it for address-correlated terminal inspection, not as
independent semantic proof or a replacement for the primary saved project.

## Bounded priority-path instruction probes

`S55PriorityInterpolationProbe.java` is a read-only Ghidra emulator script.
It checks the bytes loaded at `0x80000000..0x803FFFFF` against the CSL full
image hash, checks all 256 byte-axis bracket inputs and selected signed-axis
boundaries, and runs interpolation, companion-gain, threshold decision,
both-stage step, integration, enable-latch, selector-write and downstream
copy/add fragments with synthetic register and memory inputs. Six additional
factor-selection cases cover pointer/mask guards, mode choice, zero and capping.
The cooling probe replays entry `1 → 4`, normal exit `4 → 5`, request `0`
hold and raw `11` reset with either stock curve. Ordered slices check
delayed reads, filter carryover, and arbitration through `D000C59B`,
including a competing maximum and alternate selector. It supplies the
minuend, initial state and other competing terms; it does not emulate
the scheduler. Lookups run in separate emulator contexts, and mixed-target
slices supply the signed wide product. A separate slice checks the
type-indexed calibration banks and gate precedence.
The script rejects memory faults and changes only emulator memory. See the
[candidate assessment](../research/differences/S55_manual_CS_priority_audit.md#offline-candidate-assessment-and-instruction-probes)
for results and limitations.

For a disposable headless import with Ghidra 12.2, from the repository root:

```sh
project_dir=$(mktemp -d /tmp/s55-priority-emu-XXXXXXXX)
/home/mb/ghidra_12.2_PUBLIC/support/analyzeHeadless "$project_dir" EmuProbe \
  -import "$PWD/bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin" \
  -loader BinaryLoader -loader-baseAddr 0x80000000 \
  -processor tricore:LE:32:default -noanalysis \
  -scriptPath "$PWD/ghidra_scripts" -postScript S55PriorityInterpolationProbe.java \
  -deleteProject
rmdir "$project_dir"
```

Check for the script's `PASS: bounded helper probes` line and for any
`SCRIPT ERROR`; headless processing can report a script error while continuing
the import. This scratch project does not modify the saved annotation project.

The separate `LIMITATION` output is significant: at `0x802CD86C`,
Ghidra 12.2 truncates a wide multiply before extending the result.
For supplied operands `10000` and `0x51EB851F`, it produces `2800`
instead of the full-width mathematical product `13743895350000`.
The script's bounded-helper PASS **does not validate state 3**. The separate
QEMU TC1797 probe independently checks this instruction and two stock
arithmetic fragments, not the complete state-3 path. See the
[exact evidence and model boundary](../research/differences/S55_manual_CS_gap_analysis.md#priority-control-path).

## Bounded calibration-reference export

`S55CalibrationReferences.java` takes a matching stock Base/CS full-image path,
an output CSV path and an optional comma-separated set of hex `start:end`
calibration ranges (exclusive ends). It verifies all actual loaded bytes against
the pinned stock image before exporting existing xrefs and straight-line
COPY/add/subtract/shift constructions. It recovers a known pointer as a
regression check and clears propagated state across control-flow boundaries.
Unsupported operations, aliases through RAM, calls and initialization remain
outside this deliberately bounded scan.

The [filtered residual report](../research/differences/s55-manual-csl-evidence/transfer/static-residual-references.csv)
records source instructions, containing functions, reference kinds and image
hashes. `STRAIGHT_LINE_CONSTANT` is a constructed value, **not** proof of a
dereference or completeness. The CI command records the exact filter and runs
both tools on a disposable saved-project copy; it rejects script errors even
when headless exits zero.

To regenerate the uncatalogued-object census, run the exporter on `CS.bin`
from a disposable copy of the saved project. From the repository root, with
`project_copy` pointing to that copy's parent directory and `scratch` to a
separate writable output directory:

```sh
"$GHIDRA_HOME/support/analyzeHeadless" "$project_copy" S55_Ghidra \
  -process CS.bin -noanalysis -readOnly -scriptPath "$PWD/ghidra_scripts" \
  -postScript S55CalibrationReferences.java \
  "$PWD/bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin" "$scratch/references.csv"
python3 scripts/transfer/classify_s55_object_bounds.py \
  --references "$scratch/references.csv" --output-dir "$scratch"
```

Require `PASS: verified stock memory` and no `SCRIPT ERROR:` in the headless
log. Compare the output CSVs with the checked-in evidence. Running the
Python command without `--references` replays the retained reads, but only
the full export can recheck which competing reads were excluded.

For the Gate A survey, append `80180000:80200000 resolved-loads` after the
CSV path. `CONTEXT_LOAD_<bytes>` identifies the target of an actual load
resolved with the stock default `a9` directory and bounded fall-through
tracking. It does not model alternate directories, dispatch, paths across
calls or arbitrary computed indices. The classifier replays the reviewed
witnesses against XML-mapped instructions, rather than promoting all export
hits automatically.

`S55CoolingReferences.java` lists Ghidra's existing xrefs to the cooling
selector, controller and their inputs. Run it on `CS.bin` from the same
read-only project copy; it does not recover indirect references or establish
runtime reachability.
