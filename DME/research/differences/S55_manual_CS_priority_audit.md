# S55 CSL Manual EU6: priority control path and conversion audit

Companion document to [S55_manual_CS_gap_analysis.md](S55_manual_CS_gap_analysis.md).
See the [gap analysis decision and build gates](S55_manual_CS_gap_analysis.md#decision)
for the current transfer status and [reproduction commands](S55_manual_CS_gap_analysis.md#reproduce-the-inventory).

## Contents

- [CSL-first manual conversion audit](#csl-first-manual-conversion-audit)
  - [Priority conflicts: four lookup tables and one copied tail range](#priority-conflicts-four-lookup-tables-and-one-copied-tail-range)
    - [Downstream trace: bounded control update and bulk range check](#downstream-trace-bounded-control-update-and-bulk-range-check)
    - [Manual index reachability: conditional code paths, not gear labels](#manual-index-reachability-conditional-code-paths-not-gear-labels)
    - [What the 49 bytes can change on stock software](#what-the-49-bytes-can-change-on-stock-software)
    - [Delayed inhibit reaches a six-channel event monitor](#delayed-inhibit-reaches-a-six-channel-event-monitor)
    - [The ten state-1 conflict bytes: cells, not standalone steps](#the-ten-state-1-conflict-bytes-cells-not-standalone-steps)
    - [CSL versus Base manual: whole-table comparison, not a transfer](#csl-versus-base-manual-whole-table-comparison-not-a-transfer)
    - [Separate integrity fields](#separate-integrity-fields)
  - [Known-manual holdout](#known-manual-holdout)
  - [Audit artifacts and build decision](#audit-artifacts-and-build-decision)

## CSL-first manual conversion audit

These experiments hold unspecified inputs or bytes equal to CSL to isolate
differences. They are not the build process above. Their provisional donor
assessments do not supersede the `260a` preservation policy.

Of the **4,913** Base DKG→HG payload changes, CSL matches Base DKG at
**4,800**, already matches HG at **41**, and differs from both at **72**.
Of the latter 72, **63** have the same ordered DKG→HG value pair in all
four stock Base/Competition pairs. This shows why even a replicated
gearbox-associated change cannot overwrite a conflicting CSL object.
For example, four consecutive conflicts at `0x801B9E1F–0x801B9E22`
fall within the code-bounded `0x801B9E1E` request matrix. The XDF's “AT”
label does not establish live activation. Four more conflicts starting
at `0x801FFB78` have no XDF coverage and are inside the main payload,
not the signed descriptor: Ghidra lists a read from a word-copy loop at
`0x800EB534` and two data references. That code trace alone does not classify
the field. The [subsequent tail validation](#independent-reproduction-of-both-tail-fields)
reproduces it as a CRC-residue adjustment, not a gearbox donor constant.

For the selector pair at `0x801AE823–0x801AE824`, the four Base and
Competition controls repeat `00 02` (HG) and `00 01` (DKG); CSL is
`00 01`. MCP confirmed that the first byte selects whether the second
byte or the runtime byte at `[a0-0xB84]` feeds `[a0+0x485]`
(`0x802E8CEA–0x802E8CFC`). The stored zero therefore selects the runtime
source on that path. The exact gearbox association does not establish
an active effect from changing the second byte.

### Priority conflicts: four lookup tables and one copied tail range

The four priority windows contain 49 exact conflicts. **All 49 now have
a structural mapping and a traced code use, but none is approved for
transfer.** The 41 interior conflicts are the low bytes of signed
16-bit cells, not 41 independent parameters:

| Header | Cell start | Conflicts | Role with bit 4 set |
|---|---|---:|---|
| `0x801A5BD2` | `0x801A5BEA` | 11 | Signed threshold below which the code selects state 1 |
| `0x801A5CF2` | `0x801A5D0A` | 9 | State 3 threshold if state 1 was not selected; state 2 is the remaining outcome |
| `0x801A6538` | `0x801A6550` | 11 | Signed state 2 lookup multiplied by a separate unsigned lookup |
| `0x801A6658` | `0x801A6670` | 10 | Signed state 1 lookup multiplied by a different unsigned lookup |

Each object is 144 bytes: `06 0A`, six LE signed 16-bit first-axis
breakpoints, ten unsigned byte second-axis breakpoints, then 60 LE
signed 16-bit cells. The reader at `0x802870F2` and interpolation at
`0x80287B30` establish the cell layout; the second-axis index varies
fastest. Code at `0x802CD570–0x802CD5E0` compares the signed
`[a0-0x1884]` value with the first two lookups. The four lookups use
signed `[a0-0x1234]` and unsigned `[a0-0x1D3]` inputs. The selector is
bit 4 of `[a0-0x1F2]`; when it is clear, the code selects companion
objects instead. Both traced calls into the signed-input store
`StoreSignedControlAxisInput` (`0x8029918A`) pass the halfword from
`0xC0000260`; the byte-input store
at `0x802CBA82` can also substitute `0x801A74BD` or force
`0x801A74BE` under the conditions detailed below. This narrows
the upstream trace without establishing physical signal definitions.
The state 1 and 2 products use signed division by 64
with truncation toward zero and signed halfword saturation, then
additional scaling. These are conditional code roles, not verified
physical signals, engineering units, or dashboard modes.

For the eight tail conflicts, the common-program record at
`0x80040118` decodes as destination `0x8087FB78`, source `0x801FFB78`,
length `0x8C`. The guarded post-increment word loop at `0x800EB534`
therefore reads both `0x801FFB78–0x801FFB7B` and
`0x801FFBFC–0x801FFBFF`, even though the latter has no direct xref.
The source span ends at `0x801FFC03` inclusive: four of the copied
addresses are in the XML hole, and the SWFL does not supply their
values. The copy alone does not establish a downstream format or role.
Both ranges stay out of editable XDF
definitions. The session's `csl-priority-evidence.csv` maps all 49
addresses to their objects and stock-package provenance. The XDF fork's
local branch `s55-1a84-priority-conflicts` carries a candidate layout
note (`4f4e37b`) and now summarizes the verified roles and offsets in
the `.xdf` header description. No definitions were added or changed:
editor-enforced read-only maps and exact editable semantics remain unverified.

#### Downstream trace: bounded control update and bulk range check

The four tables shape a **stateful control value**, not a direct actuator
command. Ghidra and independent TriCore instruction reads agree on the
following landmarks. The sampled code and range records match between
the Base and CSL DKG full images and the XML-mapped `1a84-029.040.001`
program. This supports a shared static implementation, not equal runtime
behavior on `260a`, `260b`, and `4911`.

| Landmark | Observed dataflow |
|---|---|
| `0x802CBBC4–0x802CBBD6` | Bit 0 of the byte lookup at `0x801A53B8` is written to selector bit 4 at `[a0-0x1F2]`. On all ten matched stock packages, the `0` row has only even cells and the `1` row only odd cells, so bit 0 tracks the first input (a Boolean formed from the `+0x4B7` / `+0x4B8` flags and the `0x801A72E2` lookup). The later write at `0x802CCF68` is to **`[a0-0x1F0]`**, a different byte. |
| `0x802CD558–0x802CDB9E` | Separate bit 6 of `[a0-0x1F3]` gates the state machine. With it set, the state uses `[a0-0x1884]` before that value is updated. States 1 and 2 update step candidates `[a0-0x18B4]` and `[a0-0x18B0]`, respectively, after the two signed fixed-point scaling stages. The code applies further limits and selection, produces a signed step at `[a0-0x18CE]`, and integrates it into `[a0-0x1880]`. The next comparison value at `[a0-0x1884]` is bounded using `[a0-0x1BCA]` and `[a0-0x186E]`. When the enable is clear, the code instead seeds the comparison and accumulator from `[a0-0x186E]`. |
| `0x802CE576–0x802CE5EA`, `0x802CEB3A–0x802CEB5E` | On the enabled path the bounded value is published at `[a0-0x187A]` and feeds `[a0-0x1868]` after a signed floor. The routine copies the latter to `[a0-0x18E2]` and publishes the signed, saturated difference `[a0-0x18DE] - [a0-0x1868]` at `[a0-0x18EE]` and `[a0-0x18EC]`. |
| `0x802C7712`, `0x802CFF8C`, `0x802D378A` / `0x802D3794` | The dispatcher calls the state routine before these consumers. `0x802C648E` subtracts `[a0-0x18E2]` in a guarded correction, clamps the result and stores it in `[a0-0x3388]` with 16 fractional bits. `UpdateShiftRelatedControlCandidates` copies the same value to `[a0-0x1826]` and uses it in an addition. `0x802D2D32` takes `[a0-0x18EC]` into a guarded addition/limit calculation. These are control consumers, not proof of a commanded torque, shift, or rev match. |

The byte-axis source is now a **gear-index candidate** rather than a guess
from the knots. Both traced calls to `0x802EA1E6` pass `[a0-0xC85]`;
the observed application base `a0 = 0xD0008E00` makes this `0xD000817B`.
The producers at `0x80148998` and `0x80379230` map the signed byte at
`0xC0003C57` to a nonnegative code (negative becomes `200`). The writer
at `0x803104A6` can select that byte from a ratio-window classification
with ordered buckets `1` through `7`, an alternate discrete source, or
fallback/override values. `0x802EA286` stores the normalized index at
`[a0+0x4B1]`: ordinary inputs are capped at `8` or masked to `0`, and the
high-code path maps byte values `200..255` to index `9`. The stock
`0x801A74BC/BD` substitution is `09 → 09` in all ten packages; a
separate later branch can force index `8`.
This supports a transmission-related interpretation, not a verified
vehicle-state mapping for every index. The signed axis also has multiple
static producers: `0x8013A282`, `0x8013A392` and `0x8013A4F2` write
arithmetic right-shifts by one of halfwords at `0xD000283E`,
`0xD000282A` and `0xD000282C`, respectively; `0x80353E16` can write
zero. The XDF RPM interpretation remains a candidate; the upstream
signal and physical scale were not independently verified.

The saved Base and CSL DKG Ghidra programs now type the eight objects as
`S55PriorityTable6x10`, with a two-byte count header, six signed 16-bit
first-axis knots, ten byte second-axis knots and 60 signed 16-bit cells.
The shared lookup at `0x802870F2` uses a variable-dimension header pointer;
the interpolation helper at `0x80287B30` accepts cell and bracket pointers.
The bracket's count, index and 16-bit fraction follow the producer and
consumer instructions, and its two lookup locals are saved. These annotations
do not establish the signed axis's physical identity or manual runtime state.

#### Manual index reachability: conditional code paths, not gear labels

This pass uses Base manual EU6 `260a`, Base DKG EU6 `260b`, and CSL DKG EU6
`4911`, calibration `029.040.254`, common program `1a84-029.040.001`.
Competition EU6 `38a8/38aa` and US Base `260c/260d`, Competition
`38ac/38ae`, and CSL `4913` are additional package controls.
Both full analysis images are DKG.
The [index report](s55-manual-csl-evidence/priority/priority-index-reachability.csv)
records package hashes and exact identity per row; the
[object ledger](s55-manual-csl-evidence/priority/priority-object-decisions.csv)
covers all eight complete objects. Reproduce both without writing firmware:

```sh
python scripts/priority/replay_s55_priority_tables.py \
  --evidence-dir research/differences/s55-manual-csl-evidence
```

The existing namespace-aware XML mapper supplies target-address slices:
package offsets are not full-image offsets. The main calibration segment maps
source `0..0x7FBFF` to `0x80180000..0x801FFBFF`; the separate descriptor
maps source `0x7FC00..0x7FEFF` to `0x801FFD00..0x801FFFFF`.
The intervening `0x100` target bytes are not supplied. No package or full image
was modified.

**Default pointer directory.** The default directory resolves the classifier,
monitor/inhibit and reporting records to `0x801D01C8`, `0x801D3D2E`,
`0x801D3D8E` and `0x801C48AC`. The initialization and alias-adjustment
trace is saved in Ghidra; overlays remain possible, and internal reporting
handles are not decoded BMW/SAE DTCs.

**Ratio classifier.** At `0x803104A6–0x803106EE`, code calculates an
unsigned ratio and tests these closed calibration windows. Ratio zero's
physical preconditions are unresolved.

| Bucket | All four manual controls | All six DKG controls, including CSL |
|---|---|---|
| 1 | `[9600,25600]` | `[10752,25600]` |
| 2 | `[6592,9600]` | `[7040,10752]` |
| 3 | `[4864,6592]` | `[5504,7040]` |
| 4 | `[4032,4864]` | `[4352,5504]` |
| 5 | `[3328,4032]` | `[3712,4352]` |
| 6 | `[128,3328]` | `[3072,3712]` |
| 7 | **`[0,0]`** | `[128,3072]` |

A previous matching bucket is retained; otherwise the first match wins.
Manual bucket 7's `[0,0]` window means raw zero is conditionally eligible,
not that the bucket represents a seventh gear or is reached at runtime.

Source choice is separate from classification: runtime flags can select
an external signed source, `-1`, zero or a forced override. The checked
stock override gates are clear; live flag combinations are unknown.

The external conversion maps codes `1..15` to
`0,-1,0,0,1,2,3,4,5,6,7,8,9,0,0`; these codes have no verified
neutral/reverse/forward meanings.

**Normalizer and table-index override.** `0x802EA23C..286` caps positive
inputs at `8` or forces zero when `(mode & 63) == 3`; negative inputs map
to `9`. The later guarded override and runtime mode prevent this from
proving physical reachability.

| Signed source byte | Mask not active | Mask active |
|---|---|---|
| `0..7` | same index | `0` |
| `8..127` | `8` | `0` |
| `-128..-1` | `9` | `9` |

One guarded path can force index `8`; the other stock substitution is an
identity in the checked packages. The [index report](s55-manual-csl-evidence/priority/priority-index-reachability.csv)
records the normalizer, not the runtime override.

The normalizer covers byte inputs, not physical reachability. External
sources, other writers, stale state and scheduler ordering remain unresolved.

**Selection and enable.** Constant EU6 rows reduce selector bit 4 to
`bool([a0+0x4B7] || [a0+0x4B8])`, not `+4B9` or the stock package label.
See the [coding and packer trace](../driver-modes/S55_shift_selector_research.md#coding-ram-to-selector-flags)
for stale flags. On the same fresh `D0002F1E` sample, the reclassification
zero test precludes request term `W28` (`>= 40`); later activation is open.

The separate enable writer at `0x802CCF16..26` reads the
byte through `[a0-0x1A6C]` and stores its nonzero status into
`[a0-0x1F3].bit6` (a2 established at `0x802CCEE8`).
The preceding instructions `0x802CCEBE..CF14` implement a reset-priority
latch, not a fixed gearbox switch. With `S=[a0-0x1F0]`,
`F=[a0-0x1EF]`, `E=[a0-0x1F3]`, and `T` the byte at the pointer:

- Reset when `(!S.bit3 && signed16([a0-0x186E]) -
  signed16([a0-0x187A]) < signed16([a0-0x18A2])) || !E.bit1`.
- Otherwise set when `E.bit1 && (F.bit5 || E.bit3 || S.bit3)`.
- Otherwise retain `T`; publish `bool(T)` as `E.bit6`.

The subtraction is not saturated before comparison. Here `a4` points
to `E`, whose bit 1 is updated immediately beforehand.
In particular, register `d2` being set takes the **write-zero** path,
not the write-one path. The nearby `0x802CCD84` writes **another byte**
`[a0-0x1EF].bit6`, not this enable.

**Manual request predicate.** The mask read at `0x802CCDF0` is
`0x1843` at `0x80188626` in Base/ZCP manual EU6 `260a/38a8`;
the four compared EU6 DKG packages use `0x1B53`. Bits `4/8/9` differ.
Applying the manual mask to `0x802CCDE6..CEBC` gives:

```text
E.bit1 =
    W28
    && (F.bit0 || (index != 0 && !W32 && W8))
    && W4
    && ![a0-0x20A].bit0
    && W44
    && ![a0-0x1F2].bit7
```

`index` is `[a0-0x1D3]`, not a physical gear label. `Wn` denotes the
nonzero status of this invocation's word `[sp+n]`, not a new RAM signal:
`W28` is `C0000C70.bit5` stored at `0x802CC4CC`; `W32` is the
unsigned comparison stored at `0x802CBAF8`; `W8` is initialized to zero
at `0x802CC4E8` and can be set at `0x802CC610`; `W4` is computed at
`0x802CC806/814`; `W44` is the zero test of
`[a0-0x3354] & word(0x80181710)` stored at `0x802CC82C`.
This expression exposes remaining local dependencies rather than
pretending to simulate the whole routine. The manual mask disables
the additional checks gated by bits `7/8/9/10` in this request block;
the bit-6 check remains. It does **not** make enable permanent or exclude
selector-set objects. Resolving the pointer slot `D0007394` and its
initial byte, upstream producers of these predicates, and actual scheduling
is still necessary for an all-context runtime claim.

**Signed-axis family and request prerequisite, static follow-up.** The
following trace uses the same `1a84-029.040.001` code and the six EU6
`029.040.254` packages identified above. The default directory entry
`0x801541DC+0x930 = 0x80154B0C` points to calibration record
`0x801DBA74`; signed halfword `+0x16` is raw **40** in all six mapped
packages. This pointer is a default, not proof against runtime overlays.

At `0x800B351A..3524` and `0x800B42EE..42F8`, signed halfword
`D000282C` is copied to `D0002F1E`. At `0x8033C538..56A`,
`D0000AC1.bit5` is set exactly when signed `D0002F1E` is less than the
record threshold, and `D0000ACC.bit0` is set to its inverse. At
`0x8013A216..22C` the latter is copied into `C0000C70.bit5`, which is
the request term `W28` sampled at `0x802CC4C4..CC`. The wrapper at
`0x80353E00` clears that bit and the axis source when `ACC.bit0` is
clear; otherwise it runs the copy routine. There is also a separate
clear of `ACC.bit0` at `0x8012E85A` under a comparison involving
`D000282C`. Thus, **if** the indicated refreshes execute in that order
without intervening writes and the default record is selected, `W28`
requires the sampled signed `D0002F1E >= 40`. This is a necessary
condition for the manual request expression, not a sufficient enable:
the other request predicates and the latch still apply.

The axis is not simply always that same snapshot. `0x8013A260..282`
copies `D000283E >> 1` when `AC1.bit5` is set; `0x8013A36A..392`
copies `D000282A >> 1` when both `D0000A65.bit3` and `AC1.bit5`
are clear; `0x8013A4D6..4F2` copies `D000282C >> 1` when
`A65.bit3` is set. The last writer is a separate routine. The shifts
are arithmetic on signed halfwords. In the conditional ordering above,
the ordinary `W28=1` refresh selects the `282A` path if `A65.bit3`
is clear, not the `283E` path; an alternate `282C` write, other writers
and stale or reordered values remain possible. No scheduler-wide
mutual-exclusion or snapshot guarantee has been established.

The previously unknown axis producers have a common measurement-processing
link: `0x800F8894` conditionally copies `D000282C` to `D000283E` and
`D000282A`; otherwise `0x800F8BDE..8BF6` and `0x800F8C3C..8C54`
derive those two halfwords from separate sample aggregates using
`0x800F8856`, with fallback paths. The original `D000282C` also has
multiple sources, including `0x800F8CB0`. The helper performs a signed-dependent fixed-point conversion and bounds
its result to `-20000..20000`. A subsequent
[sampled-interval and XDF axis trace](S55_CS_comparison_research.md#rpm-versus-gs-shared-axis-and-sampled-interval-evidence)
shows that these aggregates come from circular-sample differences and
supports reciprocal rotational speed over the contradictory XDF `g/s`
label. A 60-event/revolution, microsecond-clock model fits both the six-
and 20-interval constants very closely, but is a hypothesis, not proof
of the event source, timer units, crank speed, or exact scale. Ghidra
omits some RAM references through `a0`,
so absence of direct xrefs is not evidence that these slots have no
writers.

This narrows the enable prerequisite and axis provenance, but **does not
resolve live selector/enable behavior or authorize a 41-byte transfer**.
Capture the actual scheduler sequence, `D000282A/282C/283E`, `D0002F1E`,
`D0000AC1.bit5`, `D0000ACC.bit0`, `D0000A65.bit3` and
`C0000C70.bit5` alongside the previously listed latch and selector
signals; obtain exact-version signal definitions or independently
validated bench measurements before assigning a physical identity.

The [path report](s55-manual-csl-evidence/priority/priority-path-predicates.csv)
records exact six-way EU6 package hashes, raw selector objects and request
masks. The replay verifies every byte-curve input and each unsigned-word-axis
bucket/clamp. All columns of each lookup row share parity, so this is a
factorized proof for the complete unsigned-halfword second-axis domain,
not an assumption that only the sampled knots execute. Focused tests
also exhaust that domain and cover latch reset priority, equality, retained
noncanonical bytes, and unsaturated signed subtraction.

The four roles are lower/upper state thresholds and state-1/state-2 signed
step shaping of a bounded dynamic control value. Their consumer paths include
correction/limit calculations and a delayed six-channel monitor inhibit, as
traced below. **A physical torque/actuator identity and a decoded diagnostic
identity remain unresolved.** Specific missing edges are the physical
definition of the signed axis/exported numeric pair, event-source meaning in
the six-channel accumulator, and internal-reporting-handle metadata. Static
index classification does not close those edges.

The default directory also resolves `[a9+0x814]` to `0x801D9B5C`;
the shared scaling byte at record `+0x38` is `63` in the six EU6
controls. Neither that value nor the cap at `10000` establishes torque
units. Exact output references and a literal-pointer search did not
identify a reader of `D0006390/6392`; computed access is not excluded.
The signed-axis source slots' conditional producers are narrowed above,
but their physical sources remain unresolved. The
[selector trace](../driver-modes/S55_shift_selector_research.md#shift-dispatch-and-consumers)
establishes startup zero-fill of the entire `D0007394` slot, not its first
nonzero target. The latch stores to the pointed byte, not the slot.
The two unrelated offset hits at `0x802995CE/0x80291726` resolve to flash.

**Current evidence boundary.** Physical attribution needs an independently
traced output/event-source mapping or exact-version signal/reporting
definitions. Actual manual activation additionally needs resolved runtime
type/coding and synchronized state, not just stock calibration bytes.
A qualified read-only capture would include `D0018DFC`,
`C0003E3C/3E3D`, `D000076C`, `D0000A95.bit7`, `D001C1B0`,
`D0009DDC`, `C0004EA8/4EA9`, `D0000B17.bit0`, `D0014287/4288/42A0`,
`D0003BA2/3BA3`, `D0003EAB`, `[a0+0x4B7/8/9]`, mode/status, shift
selector/hold/counter, the pointer slot **and its pointed byte**, comparison
inputs and request intermediates, alongside the state/output capture below.
No such capture or authoritative physical definition is present in
this evidence set. Static conditional predicates are now narrower;
physical identity and actual vehicle execution remain unestablished.

**Object conclusions.** The selector-clear lower and upper thresholds are
byte-identical between manual and CSL: retaining those bytes is an
equal-object CSL-retention candidate, not operational approval.
The other six objects remain **unresolved**, including selector-clear step
companions (four state-1 and two state-2 cells differ).
The bit-set lower/upper/state-1/state-2 objects differ in `60/15/27/28`
cells, including shared index contexts. All six first-axis rows and integer
second-axis knots `0..9` are compared; interpolation between first-axis rows
uses these same neighbors. Integer normalized indices hit exact second-axis
knots, not fractional gear positions. Enable/reset, gains, saturation and
limits can mask or alter an offline table effect; state-3 arithmetic and the
complete scheduler are not simulated by the replay.
**No whole-table transfer or 41-byte transfer is established as required.**
The classifier record itself exhibits a repeated gearbox association, but
that does not turn the downstream CSL control tables into gearbox constants.

The tail also has a **conditional bulk reader**, not a field-level
consumer. `0x800EB0B6` copies selected endpoint pairs into a range
record. Mode 3 selects the split bounds at `0x80048414`, with
`0x8087FB78` as the second start. The check at `0x800EB18E` maps
mode 3 to mode 4 and uses the full bounds at `0x80048404`;
masking the endpoint flag yields `[0x80800000, 0x80880000)`. Both
destination words fall in that range. The call at `0x800EB1BC`
passes the range pointer and length to `0x800DFD20`, whose word-load
loop feeds a memory-mapped accumulator and reads back its result.
The caller at `0x800EB4E0` compares the result to a stored word at
`0x800EB4E8`. This is evidence of **bulk check coverage when that
range is selected**, not that either source word stores a checksum,
that the check always follows the copy, or that it is the only consumer.
Keep the words out of editable XDF items. No integrity changes were made.

For stock observation, capture the enable and selector bits, both
table inputs, the **pre-update** comparison value, the stored state,
the integrated value, and the published value together. Predict the
next state and published value from the exact stock calibration and
compare against a supported read-only capture in both selector branches.
Use exact-version signal definitions or qualified bench/HIL observation
if diagnostics do not expose these internal variables. A dashboard
mode/gear log alone cannot prove the path. No physical actuator effect
or transfer is approved by this trace.

#### What the 49 bytes can change on stock software

The [offline replay](../../scripts/priority/replay_s55_priority_tables.py)
uses the XML-mapped stock tables, the signed interpolation order at
`0x80287B30`, and the comparison order at `0x802CD5E0`. Inputs below
are raw and held equal across packages, not samples taken from a car.
With the state machine enabled and selector bit 4 set:

| Raw axis inputs / prior value | Base manual `260a` | Base DKG `260b` | CSL DKG `4911` |
|---|---|---|---|
| `1200, 6` / `100` | State 1 (lower threshold `167`) | State 2 (lower `17`) | State 2 (lower `-93`) |
| `1600, 5` / `330` | State 3 (upper threshold `311`) | State 3 (upper `311`) | State 2 (upper `361`) |
| `1600, 5` / `-200` | State 1 cell `190` | State 1 cell `140` | State 1 cell `280` |
| `1600, 5` / `200` | State 2 cell `165` | State 2 cell `70` | State 2 cell `105` |

With selector bit 4 clear, the first two examples choose states 1
and 3 respectively in all three packages. In the last two examples,
the changed cells can make the update larger or smaller when the
companion multiplier is positive and the candidate is selected, but
the cap can make a larger step produce the same published value. State
3 computes an alternative step using the signed difference between
the current control input and feedback, a separate lookup and time/scale
terms; it writes the candidate at `[a0-0x18AC]` rather than the state 1
or 2 slots. The state test precedes the reset at `0x802CD5E6`;
states 1/2 write different slots and do not clear one another at the
common candidate store. The replay models the verified boundaries and
downstream integration with a supplied step, not the entire ECU schedule
or the state 3 fixed-point division path.

The difference branch now has a concrete downstream chain. When its
guard allows, `0x802D2D32` uses `[a0-0x18EC]` in the path that stores
`[a0-0x164A]` at `0x802D383C`. In the observed application context,
this is `0xD00077B6`: `0x8013AFEA` reads it signed, and `0x8013AFF8`
stores the conversion result in `0xC0003574`. `0x8012E59C` takes the
unsigned minimum of that word and a table-derived cap, adds a base and
saturates unsigned, then takes a second minimum at `0x8012E5C8`.
The result is exported at `0xC0002F9C` or replaced with `0xFFFF`
when the status gate is clear. `0x803562D0` reads the word and scales
it to a range capped at `10000` in `0xD0006390`. This establishes a
conditional limit contribution in a different module, not a physical
unit or command. No direct read of that final output was identified
in the checked Ghidra references. The correction and shift-related
branches likewise still lack a named physical endpoint after the
downstream stores described below. The missing evidence is a
version-matched measurement/consumer definition or an independently
traced output mapping, not another survey of map cell values.

The paired export clarifies what this limit is in code. `0x8012E5FA`
stores the base (`d9`) at `0xC0002F9E`; `0x8012E604` stores the
limited base-plus-contribution at `0xC0002F9C`. Bit 4 of `0xD0000A2E`
can substitute `0xFFFF` for both. The pre-gate limited result also goes
to `0xC00024CA`. The base itself is stored at `0xC00024CC` by
`0x8012E562`: it is a saturated unsigned sum of a helper result and
a shifted table lookup. The table record comes through `[a9+0x5EC]`;
the lookup's raw byte inputs are `0xD0016DD3` and `0xC0003E2C`.
This ties the companion output to the same base calculation, not to
an independently measured signal.
At `0x8012E5C8`, if the unsigned byte `0xC0004159`
is at least `0xD0000877`, the second minimum uses the base itself and
masks a nonnegative contribution; otherwise the comparator comes from a
helper of the base and another input. The limit is therefore conditional
even after the difference reaches this module.

Both exported words use `min(10000, (word * scale * 5) >> 11)` at
`0x803562D0`, with the same unsigned scale `0xC000420B`. Its writers
load byte `+0x38` through the pointer at `[a9+0x814]`; the scale is also
used to convert other words, so it is not a unique identifier for this
signal. The wrapper at `0x80356362` zeros both normalized outputs when
bit 0 of `0xD0000ACC` is clear; a separate call enters the scaler
directly. The checked Ghidra direct references show writes but no reads
of `0xD0006390` or `0xD0006392`. The guarded subtraction branch writes
the bounded correction with 16 fractional bits at `[a0-0x3388]`.
On a different path, `0x802C780A` calls the shared helper `0x80289E38`
on the same accumulator: a signed saturating multiply-add followed
by lower/upper clamps and conversion back to a signed integer
truncating toward zero. Both paths publish the signed halfword at
`0x802C7818` to `[a0-0x1D28]`, via `a14` set at `0x802C7418`.
The helper is not specific to this signal: callers also use it with
independent accumulator slots. The same routine adds another term
at `0x802C78C8`, saturates, applies an unsigned gain divided by 4096,
and stores the signed result at `[a0-0x1D26]`. After further bounds,
`0x802C792A` writes it to `[a0-0x1D2A]`. That is also the slot read
at `0x802CFFA2` in the shift-related addition, where the other
operand is the published control copy. These are not necessarily
independent effects: the two operands can share an upstream source
with different signs, gains and clamps. This is a shared-slot trace,
not proof that this writer supplied the value on any particular shift.
The shift-related branch later reads the saturated sum
at `[a0-0x1758]`: it can use it directly, compare it with another
candidate, or bound it. For example `0x802D0EC0` takes the signed
minimum with `[a0-0x1762]`; at `0x802D0F18` the selected value is
published to `[a0-0x175E]` after a signed floor from `[a0-0x1760]`.
An exact `[a0-0x175E]` operand scan found no later explicit operand,
but following `a3` reveals a read of that same value at `0x802D0F92`.
When calibration byte `0x801A90ED` is zero, the code floors that value
by `[a0-0x18E6]` and caps it by `[a0-0x17DE]`. That byte is zero in
all ten compared EU6/US controls, including `4911` and `260a`. The
result is stored in `[a0-0x1828]` at `0x802D0FCA`; the signed saturated
difference from `[a0-0x1696]` goes to `[a0-0x182A]` at `0x802D0FD6`.
An immediate-address-only search would miss the first read.
The application `a0` base `0xD0008E00` also resolves both exported
halfwords. `0x80148B4E` reads `0xD00075D8` (the bounded
candidate), scales it via `0xC00035B8`, adds the unsigned base from
`0xC000357E` and clamps before writing `0xC0003BB2`. `0x8013AA74`
reads `0xD00075D6` (the difference); its converted result is copied
to `0xC000354E` and `0xC000354C`, and its upper byte goes to
`0xC0004202`. Several relative consumers also use these halfwords
as candidates or lookup inputs. In particular, `0x802D2D52` loads
the difference into `d10`, and `0x802D3822` subtracts that same value
as part of forming the contribution written at `0x802D383C`.
The raw `d10` term is distinct from the optional `d12` copy,
which can be replaced via selector `0x801AB0F9` (zero in all ten
compared controls). Thus the shift-related and difference paths can
converge before reaching the paired limit.

The exports have further consumers:

| Export | Confirmed downstream use |
|---|---|
| `0xC0003BB2` | `0x80357EF4` sets bit 2 of `0xD0000A4E` exactly when `0xC00035C4 == 0xC00029FE` and the common value is unsigned-below the export. Another path at `0x80368DBC` adds the export to a candidate, floors at zero, saturates to an unsigned halfword, caps against a record byte shifted by eight, and writes to `0xC0003A68`. That word also has a scaled export to `0xD0006394`. |
| `0xC000354E` | `0x8013A9E2` subtracts the word from `0xC0003966`; the result is multiplied by shared scale `0xC000420B`, converted by a helper, and exported to `0xD000638E`. |
| `0xC000354C` | `0x800A90F8` adds a shifted byte from `0xC000421B` to the word and uses the sum in an unsigned comparison. |
| `0xC0004202` | No exact reader in the checked CSL Ghidra references; indirect references are not excluded. |

This establishes a status decision as well as numeric limit effects.
`0x8034AA3A` mirrors that exact bit as a byte at `0xC0005431`, and the
same routine can load another record byte into `0xC0005432` on a
qualified comparison-status transition. In parallel, `0x8032C888`
uses the original bit to gate an unsigned comparison of a lookup
result with `0xD000077A`; only when both conditions pass does
`0x8032C8AC` set bit 0 of `0xD00009E8`. At `0x8032C9A8`, that
new bit is one of several conditions that can set bit 0 of
`0xD00009E7`. These are exact bit-level consumers, unlike other
references to the same status byte that only test different bits.
Neither the status bit nor the derived decision has a verified
vehicle-facing name. None of these endpoints
establishes a physical unit, actuator, or an exclusively manual shift
path. A computed consumer or version-matched signal mapping is still
needed. In mechanic's terms: the two thresholds decide which internal
stage the computer uses, and the two step tables decide how quickly the
computer moves its internal value in stages 1 and 2. That value feeds
several corrections/limits; the evidence does not say which physical
quantity the paired output limits.

The status trace was followed one step further in the canonical `CS.bin`.
At `0x8032C9A4–0x8032C9D6`, `jnz.t` at `0x8032C9A8` tests **bit 0 only**
of `0xD00009E8`; when set, `0x8032C9D0` sets bit 0 of `0xD00009E7`.
With that bit clear, `0xD0000AEB.bit1`, `0xD0000A95.bit4`,
`0xD0000A77.bit4`, `0xD00009E9.bit2`, or `0xD00008BC.bit5` can
independently set the same output; `0x8032C9D6` clears it when those
checks all fail. This is not an exclusive consequence of the table path.
In `UpdateDelayedEventInhibitAndStatus` (`0x8012BE52`),
`0x8012BFE4–0x8012BFE8` tests `0xD00009E7.bit0`;
the true branch reaches `0x8012C00E`, setting `0xD0000A74.bit4`, and
`0x8012C012` clears bit 1 of `0xD00009E7` (not bit 0). A separate test
at `0x8012BFEC–0x8012BFF0` tests bit 1 of the same byte and shares that
branch. At `0x8012C01C–0x8012C032`, `0xD00009E7.bit2` is set if either
`0xD0000A74.bit4` or `0xD00009E6.bit2` is set. Other consumers of
`0xD0000A74` test different bits: for example, `0x80305E12` tests bit 5
and `0x803682F4` tests bit 2. This confirms internal flag propagation,
not a named diagnostic signal, message field, actuator request, or
vehicle function. The exact vehicle-facing identity remains unresolved.

#### Delayed inhibit reaches a six-channel event monitor

The next static pass follows that same bit, rather than treating every
reference to its containing byte as a consumer. It establishes a
conditional **monitoring/reporting dependency**, not a physical actuator
endpoint or a verified DTC name:

| Landmark | Observed role |
|---|---|
| `0x8012C036–0x8012C05E` | Combined inhibit `0xD00009E7.bit2` sets bit 3 and reloads byte counter `0xD000070B` from `0xD0000713`. When bit 2 clears, bit 3 stays set while the nonzero counter decrements; a later invocation observing zero clears bit 3. |
| `0x8012C062–0x8012C07E` | The routine shifts the unsigned word at `[a0-0x7C88]` right by one. With the held bit 3 set, it inserts a `1` at the index held in `0xD0000711`. The index starts at `7` and can receive an additional byte offset earlier in the routine. |
| `0x8012C0AC–0x8012C0C0` and `0x8012C10E` | The history's low bit becomes `0xD0000AE6.bit7`; separately, the earlier `0xD0000A74.bit4` snapshot becomes bit 0 of the packed halfword at `[a0-0x6B4E]`. Other inputs can independently make that packed status nonzero. |
| `0x8012C330–0x8012C34C` | The routine sets `0xD0000A74.bit6` when `0xD0000AE6.bit7`, `0xD0000A79.bit3`, or the low bit of a second history word at `[a0-0x7C84]` is set; otherwise it clears bit 6. The second history has a separate input path. |
| `0x8012B822–0x8012B826` | That exact bit 6 bypasses the counter/reporting body of `AccumulateSixChannelEventWindows` (`0x8012B7DC`), reaching the clear of `0xD0000AA0.bit0` near the return. The routine's initial history update precedes this gate and still executes. |
| `0x8012B9DA–0x8012BA10` | On a qualified, non-inhibited path, a channel index adjusts the low 12 bits of a handle through `0x8008DE64`; the result is passed to the shared indexed reporting-state helper `0x8008DF46`. That helper updates indexed state and can call `0x8008EA12`; this is not yet a decoded diagnostic code. |

The six-channel routine maintains individual and alternating-group counters,
has a `600`-count window (conditionally multiplied by a calibration byte),
and a separate `3000`-count window. It reports both indexed-channel and
aggregate handles. These observations make **misfire monitoring a candidate
function**, but do not establish it: the event source, channel-to-cylinder
mapping, invocation rate, and diagnostic metadata have not been independently
decoded. In particular, do not translate those counts into revolutions or
time, or claim that this path disables misfire detection at runtime.

The observed application initialization at `0x80116020–0x8011602C`
sets `a0 = 0xD0008E00` and `a1 = 0x800387F0`. Under that context,
the indexed reporting handle at `[a1-0x7E56]` is the stored word
`0x84D8` at `0x8003099A`; the six adjusted low-12-bit indices are
`0x4D8–0x4DD`. The aggregate handle at `[a1-0x7E2E]` is `0x84C4`
at `0x800309C2`. These are **internal handles, not BMW fault numbers
or SAE P-codes**. The pointer directory used through `a9` is selected
dynamically by `0x800EB8C4`; this pass does not assume a fixed directory
base or resolve its diagnostic metadata.

The new code ranges and handle words match the XML-mapped
`1a84-029.040.001` bytes in both Base DKG `260b` and CSL DKG `4911`
full references, identified above. The Ghidra import hash for `CS.bin`
matches the current CSL full reference
`18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89`.
Ghidra and radare2 agree on the relevant bit stores. An independent
Capstone `5.0.7` read prints immediate `1` for the clear encodings too;
do not use that rendering to interpret `st.t`. For example,
`D5 DA A7 70` at `0x8012C02C` sets bit 2 while `D5 D2 A7 70`
at `0x8012C032` clears it. Likewise `D5 DE B4 90` /
`D5 D6 B4 90` at `0x8012C346` / `0x8012C34C` set/clear bit 6.

This narrows the next static target to the indexed reporting metadata and
the six-channel event source. It also strengthens the reason not to approve
a table transfer from driver-feel reasoning alone: a conditional downstream
path can affect monitor accumulation/reporting. It does **not** show that
changing a table changes that inhibit during a real drive. The intervening
guards, alternate causes, history, scheduling and physical signal identity
still need closure. The paired numeric limit remains physically unnamed.

#### The ten state-1 conflict bytes: cells, not standalone steps

These are ten low bytes of the signed 16-bit cells in the selector-set
object `0x801A6658`, not ten independently decoded vehicle signals.
At `0x802CD558..654`, enable bit 6 must be set, the pre-update value
must be below the selected lower threshold (state 1), and selector
bit 4 must be set for this object to be read. The signed axis is a
rotational-speed candidate; the byte axis is a transmission-index
candidate, not a confirmed gear number. Neither axis has a verified physical
mapping.

The resulting interpolated signed value is stored at `[a0-0x18DC]`.
At `0x802CD66A..68C` it is multiplied by an unsigned-byte lookup from
`0x801A5738`, divided by 64 with signed truncation toward zero, and
saturated to a signed halfword. Its companion inputs are the selected
control value `[a0-0x186E]` and byte `[a0-0x1D0]`. The latter is
updated later at `0x802CDC00` on the qualifying path, so this call uses
the value present on entry to this part of the routine, not necessarily
the new value. The next scaling step at `0x802CD68E..6F2` uses a
conditional unsigned-byte factor (default `16`), divides by 16 and
saturates before storing the state-1 candidate at `[a0-0x18B4]`.
Further conditional limits, selection, integration and clamps apply;
these cells do not directly command an actuator or specify a time in
seconds. The static code ranges match the XML-mapped
`1a84-029.040.001` program and both Base DKG `260b` and CSL DKG `4911`
full reference images.

The following are exact full-cell values from XML-mapped Base manual
`260a` and CSL DKG `4911`, calibration `029.040.254`. “Low-byte-only”
is an arithmetic illustration retaining the CSL high byte; no file was
modified. Axis values are **raw**, not verified RPM or gear labels.

| Cell address | Signed-axis knot | Index knot | `260a` cell | `4911` cell | Low-byte-only result |
|---|---:|---:|---:|---:|---:|
| `0x801A6690` | 1200 | 6 | 150 | 120 | 150 |
| `0x801A669E` | 1600 | 3 | 190 | 320 | 446 |
| `0x801A66A0` | 1600 | 4 | 160 | 240 | 160 |
| `0x801A66A2` | 1600 | 5 | 190 | 280 | 446 |
| `0x801A66A4` | 1600 | 6 | 210 | 280 | 466 |
| `0x801A66B2` | 2400 | 3 | 220 | 380 | 476 |
| `0x801A66B4` | 2400 | 4 | 220 | 380 | 476 |
| `0x801A66B6` | 2400 | 5 | 220 | 358 | 476 |
| `0x801A66B8` | 2400 | 6 | 250 | 340 | 506 |
| `0x801A66C8` | 3600 | 4 | 300 | 290 | 300 |

**Seven of the ten low-byte-only results differ from both complete
stock cells.** Their manual high byte is `00` while CSL's is `01`;
the high bytes were absent from the *three-way byte conflict* set
because Base manual and Base DKG agree on them. At `(1600, 5)`, for
example, the manual cell `BE 00` is 190 and the CSL cell `18 01` is
280; retaining `01` with the manual low byte would yield `BE 01`,
or 446, not 190. It would reverse the direction of the raw difference
relative to copying the full manual cell. Interpolation also makes a
cell influence neighboring signed-axis intervals, subject to the
lookup, state and selector gates. These are stored-value consequences,
not predictions of live effects or authorization to change either byte.

#### CSL versus Base manual: whole-table comparison, not a transfer

Run `python3 scripts/priority/replay_s55_priority_tables.py --compare`. The
XML-mapped axes and dimensions match for all eight selected/companion
objects across the ten controls. For each of the four bit-4-set
objects, the full 144 bytes group by Base/Competition HG, Base/
Competition DKG, and CSL DKG, with EU6/US equality within each group.
That is strong evidence for a gearbox-associated difference in the
Base/Competition families and a separate CSL tuning. It does not show
the four tables are exclusive to manual shifting. The bit-clear
threshold companions are identical across the controls; the bit-clear
step companions also differ between `260a` and `4911` (four state-1 and
two state-2 cells). They are not candidates in this comparison.

| Bit-4-set object | Exact conflict bytes | `260a` cells differing from `4911` out of 60 | Example when changing this complete object alone |
|---|---:|---:|---|
| Lower threshold `0x801A5BD2` | 11 | 60 | At `(1600, 5)` and prior `100`, state 2 becomes state 1, using the existing CSL state-1 step (`280` instead of `105`). |
| Upper threshold `0x801A5CF2` | 9 | 15 | At `(1600, 5)` and prior `330`, state 2 becomes state 3; its separate arithmetic is not replayed. |
| State-2 step `0x801A6538` | 11 | 28 | At `(1600, 5)` and prior `100`, state stays 2 and the raw step increases `105` to `165`. |
| State-1 step `0x801A6658` | 10 | 27 | At `(1600, 5)` and prior `-200`, state stays 1 and the raw step decreases `280` to `190`. |

With all four `260a` objects evaluated together at `(1600, 5)` and
prior `100`, the state changes from 2 to 1, the step changes from
`105` to `190`, and the simulated published value changes from `205`
to `290`. With a held-equal cap of `120`, both publish `120` despite
different states and steps. With bit 4 clear, the same CSL companion
tables are used in both cases; with the state update disabled, no
table-dependent update is modeled. These are raw probes with equal
prior accumulator and comparison value, unit gains, zero additive and
floor, and no reset; they are neither scheduler emulation nor a
prediction at `0xD0006390`. A reset changes the accumulator starting
point, not the pre-reset threshold decision. No vehicle measurement or
confirmed mapping from these inputs to a real shift is implied.

**Disposition: unresolved for all four objects.** Use stock `260a` as
the preferred donor where a manual-specific shift function is
established. Do not select either complete-table alternative for a
build from these examples: the common code reads all four in a
state-dependent path also calibrated for DKG, the live selector and
physical endpoint are still unproven, and the companion/context
dependencies and protection behavior remain unverified.

##### Six-way EU6 decision table for the 41 conflict bytes

The [generated six-way comparison](s55-manual-csl-evidence/priority/priority-six-way-comparison.md)
and [byte/cell report](s55-manual-csl-evidence/priority/priority-six-way-bytes.csv)
are canonical: all 41 conflict bytes and all four complete objects group
Base/Competition HG, Base/Competition DKG, and CSL/GTS DKG, separately.
The CSL/GTS values are not ordinary DKG values; retaining whole manual
objects leaves a real CSL storage difference to assess. Reproduce with
`python3 scripts/priority/compare_s55_priority_variants.py`.

##### Offline candidate assessment and instruction probes

The [complete-cell candidate ledger](s55-manual-csl-evidence/priority/priority-cell-candidates.csv)
enumerates the 41 conflict addresses with raw axis knots, both bytes, signed
`260a`/`260b`/`4911` cells, the low-byte-only hybrid and the lookup at the
exact knot. It proposes the complete `260a` cell **only provisionally** for
each conflict; all 41 decisions remain unresolved for use in a car.
Compared with CSL, replacing those 41 complete cells would change **61 bytes**:
all 41 conflict bytes plus 20 high bytes outside the three-way conflict set.

| Object | Conflict cells | Extra changed high bytes | Different cells in entire object | Different bytes in entire object |
|---|---:|---:|---:|---:|
| Lower threshold | 11 | 11 | 60 | 99 |
| Upper threshold | 9 | 0 | 15 | 15 |
| State-1 step | 10 | 7 | 27 | 38 |
| State-2 step | 11 | 2 | 28 | 33 |
| Total | 41 | 20 | 130 | 185 |

These are alternative scopes, not cumulative edits: replacing all four
complete objects would change 185 bytes relative to CSL, including the 61
bytes in the conflict-cell proposal and 124 other table-cell bytes. The
stock headers and axes match between these two calibrations; the other
cells and their interpolation influence cannot be assumed irrelevant.
Neither copying complete cells nor copying the full objects is approved.

The [combination report](s55-manual-csl-evidence/priority/priority-table-combinations.csv)
evaluates all 16 whole-object `260a`/`4911` choices in five held-input
scenarios using the existing simplified replay. It records individual
choices and assumptions, not a recommendation. For raw axis `(1600, 5)`
and prior `100`, the CSL choice selects state 2 and a unit-gain step of
105; all-manual selects state 1 and 190. With a held cap of 120 all 16
combinations publish 120 in that model despite differing intermediate
states and steps. With prior 330, eight combinations select state 3;
their downstream value is blank because that arithmetic is not modeled.
Gains, other gates, scheduling and prior state are supplied assumptions,
not observed vehicle inputs.

The bounded [Ghidra instruction probe](../../ghidra_scripts/S55PriorityInterpolationProbe.java)
executes the actual `1a84` interpolation instructions at
`0x80287B30..BAE` with supplied bracket records, followed by separate
threshold-comparison, both step-scaling, enable-latch and selector-write
fragments, plus one downstream copy/add fragment. It checks the
entire loaded CSL reference image's SHA-256, initializes registers and
scratch memory, bounds the instruction count and rejects recorded
uninitialized reads. Calibrations are changed only in emulator memory.
The stock program package's XML-mapped bytes independently match the
CSL full image at all 3,407,360 covered addresses; the remaining image
bytes are not thereby attributed to the package.

At `(1600, 5)` the instruction helper returns CSL/manual-cell values
`-146/144` for lower, `361/311` for upper, `280/190` for state 1,
and `105/165` for state 2. At the state-1 midpoint `(2000, 5)`, the
CSL, isolated manual-cell and low-byte-only hybrid return `319`, `274`
and `402`, respectively; the negative lower-table midpoint is `-158`.
The separately initialized threshold fragment confirms equality selects
state 2 at the lower threshold and state 3 at the upper threshold, and
state 1 takes priority for the tested inverted thresholds. The two
first-stage step fragments confirm truncation toward zero for `-65/64`
and signed saturation for `32767*255/64`; the second-stage fragments
likewise check `-17/16` and `32767*255/16`. The factor-selection branches
are not exercised. These are selected tests, not exhaustive proof of the
model. Separate latch probes reproduce reset
priority, set, hold of a nonzero raw byte and published bit 6; two
selector-write probes reproduce bit-4 insertion for supplied lookup
results. The `0x802CFF8C..AC` consumer fragment copies a supplied signed
value and saturates its sum with a second supplied value at both signed
16-bit limits. These fragments do not produce their own upstream inputs.

The expanded probe separately checks signed-axis bracket examples, all 256
byte-axis bracket inputs, companion-gain interpolation and the integration
fragment. It does **not** emulate complete function calls, scale-factor
selection, selector lookup or enable-request producers, forced-index
scheduling, complete downstream consumers, interrupts or peripherals.
Full ECU execution and a matching board model remain unverified. Local
QEMU lists `tc1796`, `tc1797`, `tc27x`, `tc37x` and generic/TriBoard
machines; those names do not establish this ECU's CPU revision or device
support. The separate [MEVD17.2.G startup fixture](../../emulation/README.md)
runs the Base DKG application through a software reset, the first SSC job, and
the GPTA startup callback;
the cyclic control paths discussed here have not been run on it. Ghidra p-code
execution and r2ghidra decompilation share Ghidra
semantics, so their agreement is not independent hardware validation.
No instruction probe establishes physical identity, live reachability,
vehicle safety or firmware integrity.

##### Exhaustive bounded comparison of alternatives

The [comparison program](../../scripts/priority/prove_s55_priority_lookup.py) constructs
each complete-cell alternative separately against CSL `4911-029.040.254`, all
41 cells together, and all 16 independent combinations of the four complete
`260a`/`4911` objects. Everything outside the chosen cells or objects is held
equal to CSL; this is **not** a comparison of complete stock calibrations.

The model enumerates every signed-16 first-axis input and every unsigned-byte
second-axis input. These objects have byte knots `0..9`, so `9..255` select the
same last column. It validates dimensions, matching axes and interpolation
overflow assumptions. For the threshold decision it additionally covers all
signed-16 previous comparison values, under **equal entry values**, selector
bit 4 set and enable bit 6 set. This intentionally over-approximates possible
indices and states; counts are not probabilities or evidence of live
occurrence. Interpolation and state conclusions are exact within this model,
not a proof of correspondence for every instruction path.
With selector bit 4 clear, these particular substituted objects are not the
selected objects; with enable bit 6 clear, the traced branch seeds the
comparison and accumulator from the supplied upper input instead. These
conditional single-invocation observations do not erase differences already
stored in other state or prove equality after later scheduling, resets or
selector/enable changes.

For thresholds `(L1,H1)` and `(L2,H2)`, state 1 is selected first if
`prior < L`, then state 2 if `prior < H`, else state 3. The exact prior
intervals with different states are `[min(L1,L2), max(L1,L2)-1]` and
`[max(L1,L2,min(H1,H2)), max(H1,H2)-1]`, omitting empty intervals and
intersecting each with signed-16 values. This retains state-1 priority even
when thresholds are inverted. Exhaustive tests check the formula over the
complete prior domain for representative threshold pairs.

| Candidate | Lookup/state result in the stated model |
|---|---|
| Each of 41 individual complete cells | All have a lookup-difference witness. Each of the 20 threshold-cell alternatives has a one-step state-difference witness. |
| All 41 cells together | 2,924,647 state-different `(x,y,prior)` triples out of `2^40`; all are also in the `y=0..9` subset. |
| Whole tables: only lower manual | 2,518,223,362 triples, or 99,944,962 restricted to `y=0..9`. |
| Whole tables: only upper manual | 4,971,174 triples, all in `y=0..9`. |
| Whole tables: lower and upper manual | 2,523,194,536 triples, or 104,916,136 restricted to `y=0..9`. |

Whole-step-table choices alone cannot change this same-entry threshold state;
they can change the selected step. The four threshold choices above apply
equally to each of the four state-1/state-2 table choices. The complete
per-candidate intervals, counts and witnesses are in
[lookup](s55-manual-csl-evidence/priority/priority-formal-lookup.csv),
[state](s55-manual-csl-evidence/priority/priority-formal-state.csv), and
[same-state step](s55-manual-csl-evidence/priority/priority-formal-step-witnesses.csv)
reports. The step report's no-difference entries address only same-state
state-1/2 raw steps with equal companion gains and factors; they do not
establish equality when thresholds cause different states, or in state 3.
Reproduce the reports with `python scripts/priority/prove_s55_priority_lookup.py`.

For example, substituting only lower cell `0x801A5C06` at `x=606, y=4`
changes the modeled threshold from 82 to 83: with prior 82 and upper 414,
the CSL and alternative decisions are state 2 and state 1. The signed
bracket fraction, both interpolations and this decision were separately
checked in the instruction probe. All 21 individual state-1/2 step cells
have a modeled same-state raw-step difference with shared gain 64 and
factor 16. For `0x801A6690`, `x=821, y=6, prior=-32768`, the state-1
raw steps are 130 and 131; the bracket and both interpolations were probed.
In both stock CSL companion tables `0x801A5738` and `0x801A5696`, byte
input 11 selects value 64 at all eight signed-axis knots. The same stored
column occurs in six EU6 packages (`260a`, `260b`, `38a8`, `38aa`, `4911`,
`38b0`). Factor 16 is the default branch when the relevant pointer loaded
from `[sp+12]` is zero. These inputs and that branch are **not** proven
reachable at runtime, and the factor-selection branch was not emulated.

The separately bounded integration fragment `0x802CDB6A..9E` computes
`acc = sat16(previous_acc + selected_step + additive)` and
`comparison = min(upper, max(lower, acc))`. Supplied steps 130 and 131
can yield equal comparisons of 120 while retaining different accumulators;
if a later supplied upper limit rises, the difference can become visible.
This is a fragment trajectory with supplied post-limit steps, not an
end-to-end proof that the table witness reaches integration or a consumer.
The existing selector, latch, forced-index, reset, state-3 and consumer
traces and probes remain conditional and are not composed into an
exhaustive scheduler-aware model. The observed consumer fragment copies
and saturating-adds a supplied value; it does not prove that any candidate
difference reaches it. Physical identity, live selector/enable/index and
gain reachability, feedback, full consumers, intended
behavior and transfer safety remain unresolved. These results do not select
or approve a calibration.

<a id="tail-integrity"></a>

#### Separate integrity fields

The XML-mapped header words at `0x80180058/5C` give the inclusive bounds
`0x801B9880–0x801BB6A7`. The little-endian unsigned halfword sum of
`[0x801B9880,0x801BB6A4)` plus the word at `0x801BB6A4` equals
`0xD01FE500` modulo `2^32` in all 15 stock packages. The end pointer is
metadata, not a dereference. The observed bulk checksum range starts at
`0x80800000`; no mapping tying that reader to this subrange was established.
The directory loads above stop at the application counter bytes, not the
integrity word. This identifies stock storage, not a runtime verifier or
acceptance condition.

For the tail, the entire XML-mapped `0x801FFB78–0x801FFBFF` span was
compared across all 15 local `029.040.254` packages. Only the endpoint
words vary; the intervening 128 bytes match. The literal/xref scan found
the block-copy source/destination and payload endpoint pointer at
`0x8018003C`, not a field-specific verifier. Computed/unaligned references
remain possible. The bulk comparison at `0x800EB4E8` compares the result
from `0x800EB18E` with the separate `+0x48` record field read at
`0x800EB4E4` (corresponding store `0x800EB1EC`). The tail words are covered
data, not comparison operands.

##### Numerical tail patterns across all 15 packages

For all 15 packages, the CRC through `0x801FFB7B` is `0xBC504CA5`;
through `0x801FFBFB` it is `0x00E929A9`, a dependent result because the
intervening block is shared. The unsigned little-endian halfword sum
through `0x801FFBFB` plus the final word is `0xD01FE500` modulo `2^32`.
The first word behaves as a CRC-residue adjustment, not the prefix CRC
itself; the final word behaves as an additive complement.

##### Independent reproduction of both tail fields

The read-only [validator](../../scripts/swfl/validate_s55_tail_fields.py) derives
the first word from the mapped payload prefix and the final word using the
reconstructed first word, without either stored word as input. The
[report](s55-manual-csl-evidence/audit/tail-field-validation.csv) records **30/30**
matches with exact input provenance. This is retrospective reproduction on the
stock set, not an independent holdout, a factory verifier trace or proof of
authorized acceptance.

</details>

### Known-manual holdout

The byte rule predicts a transfer onto EU6 Competition DKG `38aa` only
when the EU6 and US **Base** DKG→HG value pairs agree and the destination
equals Base DKG. It abstains on remaining Base changes and predicts
no change otherwise. The factory EU6 Competition HG `38a8` is only used
to score the prediction:

| Result | Payload bytes |
|---|---:|
| Correctly predicted transfer | 4,640 |
| Wrong predicted transfer | 0 |
| Abstained, actual value changed | 265 |
| Abstained, actual value unchanged | 8 |
| Predicted unchanged, actual value changed | 1 |
| Correctly predicted unchanged | 518,350 |

The miss at `0x801D2CA1` is now identified as developer-label text/padding,
not an unexplained functional parameter; see [residual conflicts](S55_manual_CS_gap_analysis.md#residual-conflicts).
Among the abstentions are XDF-labeled
power/torque display filtering and a catalyst-heating torque-reserve
gradient; their labels are leads, not verified functions. The result
tests a byte heuristic on one known pair; it neither validates whole
objects nor finds changes unique to a hypothetical CSL HG.

### Audit artifacts and build decision

Retained audit output:
[49 priority addresses](s55-manual-csl-evidence/audit/csl-priority-evidence.csv)
(the superseded first-pass payload ledger and JSON summary were removed in favor
of the current [transfer review](s55-manual-csl-evidence/transfer/static-transfer-review.json)).
It uses the historical upstream XDF. The current review uses the corrected
BMW-XDFs definition; see the [research notes](00001A841D2801-research.md).
Use the current review for new decisions.

