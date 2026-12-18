# S55 CSL Manual EU6: gap analysis and build gates

## Contents

- [Decision](#decision)
- [Five-way calibration map](#five-way-calibration-map)
- [Current static transfer specification](#current-static-transfer-specification)
- [Related questions: current answers and remaining work](#related-questions-current-answers-and-remaining-work)
- [Residual conflicts](#residual-conflicts)
- [Priority control path](#priority-control-path)
- [Remaining closure sequence](#remaining-closure-sequence)
- [Package and comparison evidence](#package-and-comparison-evidence)
- [Specific clusters](#specific-clusters)
- [CSL-first manual conversion audit](S55_manual_CS_priority_audit.md) *(companion document)*
- [Reproduce the inventory](#reproduce-the-inventory)

## Decision

**Target: reproduce CSL `4911` engine behavior wherever it can be separated
from transmission behavior.** Use Base Manual EU6 `260a` as the foundation
and retain its clutch, gear/neutral and transmission-facing torque/shift
behavior. Cooling, boost, ignition and start fueling are in scope; torque
is not excluded wholesale. Trace mixed objects to both sets of consumers
before deciding which behavior can be transferred without breaking manual
operation or EU6/OBD safeguards. The target is behavior, not donor byte count.

**Current status: zero approved transfers.** Keep `260a` for unresolved
objects in any candidate specification; this is a review hold, not a
permanent exclusion from the target.
The [stock package comparison](../general/S55_vehicle_DME_identifiers.md)
identifies `260a` as the Base Manual EU6 reference for offline comparisons.

## Five-way calibration map

All five controls are EU6, `029.040.254`, and reference common program
`00001a84-029.040.001`. HG is manual; DKG is dual-clutch. The names in the
right column are XML developer-label suffixes.

| Calibration | Gearbox | Developer-label suffix |
|---|---|---|
| `0000260a` | HG, Base | `510_S55_BG2_EU6_254` |
| `000038a8` | HG, Competition | `510_S55_Comp_EU6_254` |
| `0000260b` | DKG, Base | `510_S55_BG2_EU6_DKG_254` |
| `000038aa` | DKG, Competition | `510_S55_Comp_EU6_DKG_254` |
| `00004911` | DKG, CSL | `510_S55_CSL_EU6_DKG_254` |

The [range map](s55-manual-csl-evidence/transfer/calibration-five-way-map.csv) uses the
union of Base and Competition HG/DKG contrasts as a conservative preservation
mask. Outside it, compare `4911` with both DKG controls. A Competition-shared
byte also matches Competition HG there; this is a donor lead, not a proof of
compatible objects or runtime behavior. `start_byte_*` columns sample only the
first address of a range.

### Donor rule and exceptions

For the offline candidate specification, start with `260a`. Where either
matched HG/DKG pair differs, use the value shared by the two manuals if
they agree. Outside that mask, take a `4911` change against Base DKG
`260b`, whether or not Competition also has it. Where CSL matches Base
DKG outside the mask, leave `260a` unchanged. Do not apply this rule to
identity or integrity fields.

The two manuals agree on **4,891 of 4,898** masked calibration bytes.
The remaining seven donor choices are now **retain `260a`**:

| Disputed target span (end exclusive) | Selected bytes in address order | Preserve as a unit |
|---|---|---|
| `0x801AAF34..0x801AAF39` | `FF FF FF FF 94` | 4x4 ramp table `0x801AAF08..0x801AAF3A` |
| `0x801BB6A4..0x801BB6A6` | `1E 3A` | Retain `[0x801BB6A0,0x801BB6A8)`, including the full stock integrity word `1E 3A FF C9` |

The XDF calls the first table `KF_RAMP_MDKMIN_COMF`. When `[a0-0x860].bit2`
is set, `0x802D2A08..1C` passes its header to the signed-axis,
unsigned-cell lookup `0x80286D32`; the result feeds a conditional
saturating accumulation. Competition Manual changes the second stored
axis from `[-500,-100,0,41]` to `[-500,-100,100,500]` and changes cells.
At supplied inputs `(8000,500)` both tables are at their upper endpoint:
Base Manual returns raw `660`, Competition Manual `6554`, CSL `524`.
Retaining the full Base Manual object preserves that baseline behavior.

For the second span, the default slot at `0x8015430C` points to alias
`0xA01BB6A0`; the next slot points to `0x801BB6A8`. The traced
`[a9+0x130]` paths read bytes `+0`, `+1` and `+2` for counter comparisons,
but do not read `+4..+7`, a [separate integrity word](S55_manual_CS_priority_audit.md#tail-integrity).
Keep the span intact, including `C9` at `0x801BB6A7`, which the byte rule
alone nominated for CSL. The field-specific runtime reader is unverified.
The [manifest](s55-manual-csl-evidence/transfer/static-transfer-review.json) records
the exact five-way values and the program byte checks behind the decisions.

Outside the mask,
**8,138** bytes nominate CSL. Review the result at whole-object boundaries:
seven is the count of **manual donor disagreements**, not the count of
unresolved objects or dependencies. In particular, six known objects span
both manual and CSL differences; do not splice them byte by byte.

| Direct `260a` versus `4911` differences | Bytes | Mapping decision |
|---|---:|---|
| Inside transmission-preservation mask | **4,857** | Retain `260a` |
| Outside mask; CSL = Competition HG = Competition DKG | **2,884** | Competition-shared calibration candidates |
| Outside mask; CSL differs from both Base and Competition DKG | **5,254** | CSL-specific calibration candidates |
| Known identity/integrity fields | **18** | Exclude from tuning-donor rules |
| Total | **13,013** | Complete direct-difference accounting |

The mask contains 4,898 non-metadata bytes, 41 already equal to CSL. Of those
4,898, 4,889 repeat the exact HG/DKG values in both pairs; seven are Base-only
at `[0x801AAF32,0x801AAF39)` and two vary by pair at
`[0x801BB6A4,0x801BB6A6)`. Outside registered storage are **104**
Competition-shared, **3,049** CSL-specific and **4,169** preservation-mask
differences. These are byte counts, not object or function counts.

### Mixed calibration storage: bounds closed

All six mixed spans in the original storage overlay now have code-backed
bounds. The [mixed-object ledger](s55-manual-csl-evidence/transfer/mixed-object-boundaries.csv)
records readers, five stock hashes and exact comparisons:

| Span `[start,end)` | Different outputs at common raw knots (`260a` vs `4911`) |
|---|---:|
| Lower threshold `0x801A5BD2..0x801A5C62` | 60 / 60 |
| Upper threshold `0x801A5CF2..0x801A5D82` | 15 / 60 |
| State-2 table `0x801A6538..0x801A65C8` | 28 / 60 |
| State-1 table `0x801A6658..0x801A66E8` | 27 / 60 |
| Request companion `0x801AC364..0x801AC482` | 33 / 120 |
| Request matrix `0x801BA01E..0x801BA11E` | 98 / 256 |

For the last matrix, default directory slot `0x80154264` points to
`0xA01B9D1E` (alias of `0x801B9D1E`); the call at `0x800699DE` passes
record `+0x300` to a stride-16 unsigned-byte reader. The actual column and
row knots are at `0x801BAA45` and `0x801BAA78`, identical across all five
controls. `0x801BAA67` feeds a different bracket. The XDF's “AT” label
does not prove the manual path cannot reach this matrix. Preserve all six
complete `260a` objects and their dependencies; a raw-knot comparison is
not a runtime or physical equivalence test.

### Candidate bytes outside the original catalog

The [classification ledger](s55-manual-csl-evidence/transfer/uncatalogued-object-classification.csv)
partitions the frozen workset exactly once. Grades measure storage evidence,
not permission to transfer:

| Evidence | CSL-specific | Competition-shared | Total |
|---|---:|---:|---:|
| Code-bounded object or array | 2,826 | 78 | 2,904 |
| Fixed-width read only; enclosing object unproven | 222 | 26 | 248 |
| Stock integrity field; runtime reader open | 1 | 0 | 1 |
| Unresolved | 0 | 0 | 0 |
| Total | 3,049 | 104 | 3,153 |

The [Gate A reader ledger](s55-manual-csl-evidence/transfer/gate-a-reader-trace.csv)
reconciles all 313 starting ranges (492 bytes) with **0 unresolved bytes
remaining**. Lookup, pointer-cache, ROM-descriptor, and indexed-array traces
bound **242** formerly unresolved bytes into complete objects and classify
**14** directory/descriptor-backed scalar bytes as fixed-width reads (with
`0x801BB6A7` classified as `integrity`). The final 129-byte closure covers:

- **Eight non-directory curves and matrices (29 bytes):** `0x80184BAA` (14x10
  16-bit matrix, `0x8024EA3A -> 0x802873F2`), `0x8019B374` (6-knot curve,
  `0x8024DC50 -> 0x80288840`), `0x8019B3DC`/`0x8019B3EE` (4- and 6-knot curves,
  `0x8024E0C8`/`0x8024D688 -> 0x802883B6`), `0x801A7F5A` (6-knot s16/u8 curve,
  `0x802FCE28 -> 0x80288608`), `0x801ABD7C` (8x8 matrix,
  `0x802D6FBC -> 0x80286DF2`), `0x801AF07C` (6-knot u8/u8 curve,
  `0x802EBE08 -> 0x80288520`), and `0x801B7A40` (6-knot s16/s8 curve,
  `0x802F6A4A -> 0x80288442`).
- **Seven directory-backed tables and arrays (92 bytes):** `a9+0x1E4`
  `0x801BD43A..0x801BDD56` (583x4-byte `(u16,u16)` records cached at
  `[a0]-29380` by `0x800E2244` and indexed via ROM `u16` table `0x800598EA`
  max 582 at `0x8008D27C`/`0x8008D3CA`/`0x800E140A`), `a9+0x1F0`
  `0x801BEB36..0x801C4444` (11,399x2-byte `u16` inhibition array cached at
  `[a0]-32192` by `0x8008FB24` and indexed via ROM `u16` offset table
  `0x80058668` max 11,399 at `0x8008FC44`/`0x800E9010`/`0x800E980A`),
  `a9+0x704/+192` `0x801D79E0..0x801D7A3C` (8x4 16-bit map,
  `0x8013421C -> 0x800C1BA6 -> 0x800C2EC0`), `a9+0x7AC/+46` and `+90`
  `0x801D912C..0x801D9158` and `0x801D9158..0x801D9184` (two 4x11 unsigned8
  maps using external axes at `+190`/`+202`, `0x800BAF16 -> 0x800C22A6`),
  `a9+0x86C/+8` `0x801DAA22..0x801DAA32` (8x`u16` external-axis cells,
  `0x80368C46 -> 0x800C1C9C`), and `a9+0x86C/+90` `0x801DAA74..0x801DAA9A`
  (19x16-bit indexed cells clamped `< 19`, `0x80368A8E`/`0x80368B82`).
- **Five directory/descriptor-backed scalar fields (8 bytes, `direct-read-only`):**
  ROM descriptor `0x8004878C`/`0x80048790` (base `0x80048504`, stride 20,
  `0x803718E6`/`0x80371918`/`0x80371978`) targeting `0x801CD524` (1B) and
  `0x801CD564` (2B); `a9+0x258/+276` `0x801CD884` (1B upper clamp,
  `0x80118492`/`0x801184FE`); and `a9+0x7E8/+2` and `+6`
  `0x801D95EA`/`0x801D95EE` (2B each, `0x8037B4EE`/`0x8037B504..10`).
- **Audit of all 248 `direct-read-only` bytes:** All 149 constant-address
  direct-read sites (233 bytes) and all 10 directory/descriptor-backed scalar
  fields (15 bytes) were audited; none use indexed addressing (`addsc.a`) into
  an uncatalogued array or table (the three multi-target sites `0x802596EE`,
  `0x80280822`, and `0x802F2594` are branch-selected standalone scalar pairs).

All grades still retain `260a`; Gate A object-inventory closure is a storage
prerequisite, not approval to transfer.
Reproduce with `python3 scripts/transfer/classify_s55_object_bounds.py --output-dir <scratch>`;
the [full-export procedure](../../ghidra_scripts/README.md#bounded-calibration-reference-export)
independently checks the retained Ghidra read evidence.

## Current static transfer specification

The [manifest](s55-manual-csl-evidence/transfer/static-transfer-review.json),
[range ledger](s55-manual-csl-evidence/transfer/static-transfer-ranges.csv) and
[storage catalog](s55-manual-csl-evidence/transfer/static-transfer-storage.csv) use the
pinned BMW-XDFs definition. They account for all 523,264 payload bytes, not every
object or dependency. XDF labels and scales are leads; conditional code
paths are not evidence of live activation. Equal storage is not evidence of
equal behavior when selectors or inputs differ.

The payload is `[0x80180000,0x801FFC00)`. Keep the XML hole
`[0x801FFC00,0x801FFD00)` and signed descriptor `[0x801FFD00,0x80200000)`
separate. Do not treat the program, uncovered dump bytes, identity or derived
integrity fields as tuning donors. Map source offsets through the XML; only
full-image offsets are `target - 0x80000000`. `--require-ready` reports
the no-go as nonzero. Neither review mode emits firmware.

## Related questions: current answers and remaining work

Do not reopen these completed static checks. Their bounds are the gaps to close.

| Check | Observed | Not established |
|---|---|---|
| Package identity and mapping | Mapped program and calibration match all four local DKG images; stock Base Manual EU6 `260a` is the comparison baseline | Uncovered bytes and bootloader provenance of the reference images |
| Priority conflicts | 41 conflicting bytes are parts of signed cells in four typed objects; full objects group HG, ordinary DKG and CSL/GTS | Manual activation and effect of preserving whole objects instead of CSL |
| Residual conflicts | 20 have code-backed containing objects; three are part of a stock subrange integrity word | The integrity word's field-specific reader is unverified |
| Tail integrity | 30/30 stock words reconstructed; separate bulk-check record field traced | Field-specific verification and authorized acceptance |
| Competition holdout | One apparent missed change is developer-label padding; 265 changed bytes were abstentions | Whole-object inference and anything unique to a hypothetical CSL HG |
| BM3 rev matching | The [matched M2 CS captures](../driver-modes/S55_shift_selector_research.md#matched-bm3-m2-cs-eco-onoff-pair) isolate Eco OFF to selector `1` (XDF “Rev match - 3”). The stock manual/DKG difference is in selector `2`, the branch selected by firmware Sport (in-car Sport+) when hold is clear. | Physical inputs, the stock torque request, and separate Sport, Sport+, and DSC OFF toggle behavior |

## Residual conflicts

This follow-up uses common program `1a84-029.040.001` and EU6
`029.040.254` controls `260a/260b`, `38a8/38aa`, `4911`, `38b0`.
Exact-xref queries returned no references to the sampled conflict cells.
That is **not** absence of use: straight-line pointer construction recovers
the following references. The reproducible exporter
[`S55CalibrationReferences.java`](../../ghidra_scripts/S55CalibrationReferences.java)
checks actual loaded memory against the stock image, exports existing references
and bounded COPY/add/subtract/shift constants, and forgets state across control
flow and unsupported writes. A constructed constant is not itself a memory
read or proof of a call's activation.

| Conflicts | Containing object / new static answer | Decision |
|---|---|---|
| Five bytes at `0x801A73D6/D8/DA/DC/DD` | Header `0x801A73C8`, 26 bytes: count 6, six signed-halfword knots, six signed-halfword cells. `0x802CD22E/236` forms the pointer and calls `0x802884B4`; result goes to `[a0-0x18EA]` and conditionally contributes to `[a0-0x188C]`. Manual knots differ from CSL, so matching cell indices are not matching inputs. | Preserve full `260a` object; input/output physical meaning and interactions unresolved |
| Two bytes at `0x801AC395/397` | Header `0x801AC364`, 286 bytes, 10x12 16-bit cells starting `0x801AC392`. Both conflicts are **high** bytes. Pointer constructions at `0x802D6B56` and `0x802D7C02` select this companion conditionally; the paths include ordinary lookup and inverse use. | Preserve `260a`; full lookup/selector/inverse dependencies required |
| Two bytes at `0x801ACA8E/CAA8` | First unsigned-halfword knots of separate 26-byte curves `0x801ACA8C/CAA6`, not cells. Calls at `0x802D7650/7638` use unsigned-axis/signed-output helper `0x80288840`; outputs are stored at `[a0-0x152E/1530]` and conditionally blended into `[a0-0x1532]`. | Preserve axes and cells together; guards, scale and physical output unresolved |
| Nine bytes in `0x801B9E..` / `0x801BA0..` | Six are in the `0x801B9E1E` matrix (record `+0x100`, call `0x80069A34`); three are in the `0x801BA01E` matrix (`+0x300`, call `0x800699DE`). Both are 16x16 unsigned-byte grids using the same column and row brackets. | Preserve both objects and axes; manual activation unresolved |
| Two bytes `0x801BAA89/AA9A` | First unsigned-byte knots in adjacent eight-knot curves `[0x801BAA88,0x801BAA99)` and `[0x801BAA99,0x801BAAAA)`, both read via `0x8006C55C` | Preserve both complete `260a` curves; physical meaning and activation unresolved |
| Three bytes `0x801BB6A4..A6` | First three bytes of the stock additive complement at `[0x801BB6A4,0x801BB6A8)` | Preserve the full `260a` span; see [donor rule and exceptions](#donor-rule-and-exceptions) |

**Adjacent curves.** The default `[a9+0x88]` entry at `0x80154264`
resolves to `0xA01B9D1E`. The pointer loaded at `0x800692CE` feeds
offsets `+0xD6A` and `+0xD7B` at `0x80069386` and `0x8006939C`; calls at
`0x80069396/93A4` pass the same unsigned byte from `D0016D90`. The
helper reads the count and first knot at `0x8006C55C` and `0x8006C560`, then
clamps to the first/last unsigned-byte cell or interpolates; the
17-byte layout is a count (`08`), eight knots, and eight cells.
The first knots are `03/03` in both manual controls, `06/06` in both
ordinary DKG controls, and `02/00` in CSL. Neither is part of the preceding
request-matrix row axis, whose 16 knots end just before `0x801BAA88`.
The `0x801BAA88` result from `0x80069396` is stored at `D001729E`; the
`0x801BAA99` result from `0x800693A4` is combined with it using the factor from
`0x800693BA`. The result is stored at `0x800693D2`, clamped to a byte,
and published at `0x80069418` to `C00025A2`. These are code roles, not
physical interpretations.

**Directory tail.** A halfword-aligned scan of the two XML-mapped program
segments for literal `ld.a aN,[a9]0x130` encodings found three sites:
`0x80072D7A` (one-byte `+1` read), `0x80072DB4` (one-byte `+2` and `+0`
reads), and `0x8007FA12` (one-byte `+2` read at `0x8007FA24` on the
flag-clear branch). None covers `+4..+7`. The existing bounded Ghidra
export over `[0x801BB69C,0x801BB6B0)` returned only adjacent directory
references to `0x801BB6A8/AE`. Neither search excludes alternate pointer
construction, pointer copies or wider indirect reads. `0x800EB8C4`
selects the directory from `[root+0x1C+4*context]` via `D0019B6C`.
`0x800EBA22/3E` reads a directory pointer word; `0x800EBA44–4C`
translates the address, but does not dereference the integrity word.
The three conflict
bytes are separate from the 492-byte candidate workset; only the fourth
integrity byte `0x801BB6A7` is a candidate. The manual-only donor
disagreement covers only `0x801BB6A4–A5`.

The five signed curve knots are not the same operating points: manual first
axis is `200,1000,1600,2400,3200,4400`; Base DKG and CSL use
`600,1000,1800,2400,3200,5000`. Manual cells are
`200,400,500,600,725,1000`, Base DKG
`320,250,250,350,700,2300`, and CSL/GTS
`220,110,100,100,700,2300`. These are raw values without verified units.

**Holdout miss closed at the storage level.** `0x801D2CA1` is offset 23
in the null-padded developer-label text starting `0x801D2C8A`.
For `38aa`, it is ASCII `4`, the last character of
`510_S55_Comp_EU6_DKG_254`; for `38a8`, it is zero padding after
`510_S55_Comp_EU6_254`. All 15 extracted labels match their XML developer
comment suffixes after `6MC9ED0B#` exactly; see
[identity evidence](s55-manual-csl-evidence/transfer/static-identity-labels.csv).
This is not a newly discovered missing torque parameter. The original holdout
count is retained rather than retrospectively improved by excluding this byte.

## Priority control path

The canonical detailed threshold, selector, gain, consumer and monitor traces
are retained in the expandable audit below. Their code roles are narrower than
the physical interpretations; none currently authorizes a transfer.

The new supplied-input factor model is `dynamic_step_factor` in
`replay_s55_priority_tables.py`. For states 1/2/3, a nonzero supplied context
pointer and bits 0/1/2 of `0x801A74D2` enable the dynamic branch; otherwise
the factor is 16. Internal mode 3 selects bytes `0x801A74C1/C0/BF`,
other modes `0x801A74C7/C6/C5`. Instructions extract product bits 7..22
and cap at 255. The earlier unsigned-byte lookup result supplies the other
operand. Six state-1 fragment probes cover pointer/mask guards, mode choice,
zero and saturation. They do not prove those supplied inputs occur in a car.

**State-3 tool limitation.** The instruction probe found a concrete discrepancy
at `0x802CD86C`, bytes `73 02 6A 00`, decoded as `mul e0,d2,d0`.
With `d2=10000`, `d0=0x51EB851F`, the full signed 64-bit mathematical
product is `13743895350000`, but this Ghidra 12.2 p-code execution produces
`e0=2800`. Its p-code multiplies two four-byte inputs into a four-byte
temporary, then sign-extends that truncated product to eight bytes.
The preceding supplied-input divide produced `10000` as expected; the
discrepancy is in the subsequent wide multiplication, not the divide.
The revised probe reports this as **LIMITATION**, not successful state-3
validation. Local `r2` confirms the instruction decoding; r2ghidra shares
Ghidra's semantics and is not an independent arithmetic check.

**Independent bounded arithmetic.** The [TriCore V1.3/V1.3.1 ISA reference](https://the07k.wiki/upload/8/87/Tc_v131_instructionset_v138.pdf)
describes the 64-bit extended destination and even/odd register order.
On QEMU 10.2.2 (`tricore_testboard`, CPU `tc1797`), the exact opcode
returns `d1:d0 = 00000C80:00000AF0` for the original fixture. Four further
vectors cover negative products and low-word overflow. Run
`python3 scripts/priority/probe_s55_state3_qemu.py` to replay the pinned CSL bytes:
`[0x802CD83A,0x802CD884)` checks zero-divisor bypass, signed normalization
by 100, and halfword saturation on 14 supplied input pairs;
`[0x802CD92E,0x802CD944)` checks the signed reciprocal-by-625 result on
seven supplied products. This resolves the wide-multiply discrepancy for
these fixtures, not the Ghidra p-code bug. It does not identify the physical
MCU or validate the complete state-3 path, including lookup composition,
reset, integration, or delayed feedback.

## Remaining closure sequence

**Gate A is closed** and **Gate D's offline review is complete** across all
five dependency groups (`transfer_allowlist: []`). Remaining offline work is
**B** and **C** (in parallel), then **E** before any build; **F** is the
pre-release validation gate. Gates apply to the dependency group being
reviewed: an unresolved branch blocks that group if it cannot be shown
irrelevant, not unrelated static mapping.

| Gate | Status / work | Close when |
|---|---|---|
| **A. Build the object inventory** | **Closed (`0` unresolved of `3,153` uncatalogued candidate bytes):** `2,904` `code-bounded` bytes, `248` standalone `direct-read-only` scalar/directory bytes (including all delayed-base sites), and `1` integrity byte (`0x801B7C54`), pinned in `scripts/transfer/classify_s55_object_bounds.py` and `uncatalogued-object-classification.csv`. | Record bounds, readers, consumers and evidence grade or retain explicitly. No byte-mask hybrids. |
| **B. Recover the active manual path and prove the bounded model** | The [selector trace](../driver-modes/S55_shift_selector_research.md#conditional-path-in-the-common-program) establishes a conditional block-8 `FE01` fallback before the type seed and gated packer, two copies into `[a0-3233]`, and startup zeroing of `D0007394`. Still resolve special coding, the `D0003BAA` producer, the nonzero pointer setup and cross-task freshness; compose the state-3 slices. | Replay covers guards, gains, fallback, reset, delayed feedback and masked/exposed differences. Authoritative signals or supported captures must establish physical inputs and actual activation separately. |
| **C. Separate stock integrity from packaging** | Trace verifier roles and distinguish the two stock tail fields, bulk-check record, signed descriptor and other layers. Resolve the authorized packaging and recovery route separately; do not transplant descriptors. | Acceptance requirements and authorized process are documented; stock CRC/additive reproduction alone does not satisfy this gate. |
| **D. Review behavior by dependency group (after relevant A/B work)** | **Offline review complete (`transfer_allowlist: []`):** all five groups have byte-pinned code traces and matched-input witnesses in [`dependency-group-review.json`](s55-manual-csl-evidence/transfer/dependency-group-review.json). Cooling (`[0x8018AFAE,0x8018AFC0)`) is the sole offline candidate with its OS scheduler partition closed; Boost is `blocked`; Torque (including all 6 mixed objects), Ignition, and Start Fueling/Catalyst/OBD are `retain-260a`. | Each group has linked offline evidence for `retain-260a`, `reviewed CSL candidate`, or `blocked`; document what retained objects prevent matching CSL. Check dependencies of unchanged storage too. |
| **E. Review a candidate specification before building** | Pin baseline/donor hashes and XML target spans. Require independent review of complete, compatible objects and an explicit allowlist; compare the proposed output diff against it. | No unknown or partially replaced objects, unaccounted diffs, or implicit changes to manual/protection dependencies. Report which CSL behaviors are out of scope or still blocked; do not call an incomplete subset CSL equivalent. |
| **F. Validate the candidate before release** | Confirm hardware, fuel and aftertreatment are appropriate for the comparison. Use qualified bench/HIL and controlled measurements to compare stock `260a`, intended CSL behavior and the candidate across steady state, shifts, cold start, faults and fallback. Use the authorized route from C and assess applicable emissions/OBD requirements independently. | Agreed manual behavior, protection margins and EU6/OBD criteria pass with measured evidence; recovery is verified. This is a release gate, not a prerequisite for offline research. |

Supporting traces live in [request/selector and inverse paths](../driver-modes/S55_sport_torque_map_research.md),
[manual shift/timer](../driver-modes/S55_shift_selector_research.md),
[boost dependencies](../driver-modes/S55_boost_offset_research.md),
[ignition protection before the alternate gate](S55_CS_comparison_research.md#ignition-related-tables-and-the-gate),
[thermal/start-up evidence](S55_CS_comparison_research.md#coolant-target-curves),
and the Gate A/D ledgers under [`s55-manual-csl-evidence/transfer/`](s55-manual-csl-evidence/README.md).
Record evidence-backed names in the saved Ghidra project and keep replay
annotations aligned; preserve uncertain interpretations as candidates.

### Whole-group transfer review

**Allowlist: empty.** Default to `retain-260a`, including storage outside this
review. [Machine-readable decisions and witnesses](s55-manual-csl-evidence/transfer/dependency-group-review.json)
compare XML-mapped Base HG `260a` and CSL DKG `4911`, both EU6 `029.040.254`
with program `1a84-029.040.001`. `blocked` also means keep stock for now.
Numbers below are raw values at identical supplied inputs, not engineering
units, live activation, or new calibration values.

| Group | Decision | Matched-input result and blocker |
|---|---|---|
| Torque request, load and limiting | **Retain `260a`**, including all six mixed objects and their dependencies | Both 12x10 lookups return `5500 → 6500` before slew-rate filtering (`0x80289E60`) into `[a0-6108]` (`0x802FD2D8`) and the primary torque ceiling `[a0-6110]` / `[a0-6106]` (`0x802FD264/2E8`), directly raising manual clutch/drivetrain torque without OEM manual-CSL protection. The load selector `0x8019C572` (`1 → 0` at `0x8028FA34–46`) switches the cap source from `0xC000038C` to `[a0-0x17CC]`, which has a single writer in `1a84` (`0x802FCB1A`, torque-arbitration output) and 7 readers (`0x802AEA74` etc.); for supplied max `20000` and fallback `18000` the cap path gives `19500 → 18000`. |
| Boost offset, compressor and regulation | **Blocked** | All 36 offset knots agree, but the `0x801A2310` switch (`0 → 1`) changes the ratio intermediate `1000 → 2000` for denominator `32768` at `0x802C41B4–DC` and stores it to `[a0-7528]` (`0x802C41EA`), which feeds both the boost mode/compressor lookup (`0x802EB280`) and the PID regulator's `(d0<<13)/[a0-4592]` ratio (`0x802EC844–7C`, gated by `0x801B0923`). The compressor table `0x801AFA84` differs at 20 of 300 common knots (`0x802EC248`, `0x801B0927=0` in both), and P (`0x801AF1DC` at `0x802EC2EE`), D (`0x801AF292` at `0x802EC326`), and I (`0x801AF8A4` at `0x802ECE8E`) + limit curves `0x801B08FE`/`0x801B0910` (`0x801B092B=0`) form a tightly coupled closed-loop system; wastegate actuator envelope and Gate F bench/dyno validation remain open. |
| Ignition, knock and component protection | **Retain `260a`** | At raw `(500,17000)`, the protection lookup `0x801B3E76` stores `120 → 16` unconditionally at `0x802F5EC6–CE` before the cleared `0x801B2F7C` gate (`0` in both stocks); `0x801B3D70` repeats the same pattern at `0x802F5F16–22`. Main and fallback spark tables also differ and are calibrated for CSL's charge-air/water-injection thermal margin; final spark and Gate F knock/thermal margins remain open. |
| Cooling target and selection | **First offline allowlist-review candidate (scheduler partition closed offline); retain `260a`** | Stock entry, non-reset exit, and OS task-mode partitioning are traced offline: normal cooling (`0x800640F0 → 0x8036C582 → 0x8025D13C`) and alternate fixed-`11000` writer (`0x80061B4C → 0x8036C562 → 0x80283318 → 0x80283362`) are mutually exclusive on `(D0000ACC.bit0 == 1 && D0000A25.bit0 == 0)`, and `0x80234532` (`C00002D6 → D000ABBC`) is a startup/init seeder (`0x80062FD4 → 0x8036C104 → 0x8029E91E`). Bounded arbitration can carry the difference into `D000C59B` after exit or mask it; retain `260a` pending Gate F thermal/EU6 validation. See [offline cooling decision](#offline-cooling-decision). |
| Start fueling, catalyst and OBD | **Retain `260a`** | Sole reader `0x802C372A–46` multiplies `0x801A1A80` (`2535 → 7605` at raw `(900,9000,4800)`) by the `0x802883B6` lookup (`>> 15`, `sat.hu`) into `[a0-7596]`. The catalyst-labeled signed upper bound `0x801849D4` (`200 → 75`) clamps `[a6]+4` at `0x8024E2A8–C4` before saturating accumulation into `D000B5B6` (`1150 → 1075`, with `D000B5C8 → [a0-8446]` at `0x8024D302`) and is also read at `0x803275BA/6A6/70A` and `0x80328A8E`. Separately, `D0000A74.bit6` is read at 23 sites across `1a84` (including the six monitor channels `0x80304168..0x80306258`); preserve all dependencies pending EU6/OBD validation. |

Reproduce with `python3 scripts/transfer/review_s55_dependency_groups.py --output <scratch.json>`.
The report pins stock code anchors and suppresses exact-knot counts for axes
with repeated or unsorted knots rather than assuming a tie rule. Ghidra
annotations record the downstream RAM reads and stores; local radare2
disassembly checks instruction order and signedness. To reopen a blocked
group, close its specific dependencies above and show that the whole group
preserves required manual and EU6/OBD behavior. Unchanged lookup storage
alone is not grounds for an allowlist entry.

#### Offline cooling decision

**Review only `[0x8018AFAE,0x8018AFC0)` as the first offline candidate.**
The whole 18-byte code-3 curve contains all ten differences in the
reviewed cooling windows. The [JSON ledger](s55-manual-csl-evidence/transfer/dependency-group-review.json)
pins both objects and matching request, ramp and protection storage across
five stocks. Code-3 lookup outputs differ at 32,766 of 65,536 signed
inputs; that is a lookup-domain count, not a runtime range.

**Stock entry and normal exit.** `0x80354314` scales `C0003CF0` into
signed `D000ACA2`. Bytes `106/107` give `315/322` around the raw-4
threshold `320`; bytes `113/114` give `367/375` around the raw-5
threshold `370` (`0x80266028`). With competing requests inactive and
`C0000C70.bit5` set, raw `5` wins even while the raw-4 predicate is
true. The producer writes a non-reset request only when active and
pending agree. Held `1 → 4` and **`4 → 5`** both commit on call six
from timer zero (`+12000`, saturating at `65535`). The exit publishes
the old code-3 target on calls 1–2 and the common code-4 target `8000`
on calls 3–6. Request `0` still does **not** exit raw `4`; raw `11`
is a separate reset. The code-3 bit-4 alternate gate has a stock-disabled
setter (`0x801B367B`).

**Read and arbitrate.** In `0x8025D13C`, transition precedes controller
and target publication follows it. At `0x8026164A` the controller
therefore sees the prior publication if no other writer intervenes.
The scheduled controller uses `D000BA7E/BA80` for raw/filtered error
(not alternate-controller `D000BABE/BAC0`). The filtered lookup
`0x801B31B4` feeds `D000C5AC`, unless previous raw minus filtered
and new raw error are both negative. The raw lookup `0x801B3216`
feeds the bounded Q16 accumulator and `D000C5A1`. Both compete in the
max capped at `255` (`D000C5A7`). Raw `4/5` map to target codes `3/4`
but both map to protection selector `1` (`0x801B3278`), so the tested
exit does not change the protection selector. Code `1` picks the
aggregate, `2/3` pick flash bytes, and `0/4` pick the alternate term;
both selectors must be below `5` for a new selection. The result at
`D000C5A4` is then conditionally scaled to `D000C5A5` and mapped by
`0x801B313E` to `D000C59B` (store `0x80261CF6`).

| Paired instruction slice (`260a` / CSL curve only) | Target read | Raw error; filtered error | Aggregate `C5A7` | Published `C59B` |
|---|---:|---:|---:|---:|
| Second code-3 read | `9500 / 8500` | `500 / 1500`; `0 / 30` | `17 / 31` | `40 / 51` |
| First read after exit commits | `8000 / 8000` | `2000 / 2000`; `140 / 210` | `69 / 77` | `81 / 88` |
| Same post-exit states, competing `C59F=200` | same | same | `200 / 200` | `187 / 187` |
| Same terms, supplied raw `6/6` control selects flash `255` | same inputs to arbitration | same | `69 / 77` | `233 / 233` |

The probe supplies the common minuend `10000`, initial Q16 state and
competing terms. It runs the transition, prior-target read, protection
and new publication in wrapper order on every exit tick with filter and
accumulator carryover. The OS task-mode partition for competing target
writers is now closed offline: `0x800640F0 → 0x8036C582 → 0x8036C1C2 →
0x8025D13C` (normal cooling) and `0x80061B4C → 0x8036C562 → 0x80283318 →
0x80283362` (fixed `11000` + alternate controller + `0x802833EA`) test the
identical mode gate `(D0000ACC.bit0 == 1 && D0000A25.bit0 == 0)` with opposite
dispatch branches, while `0x80062FD4 → 0x8036C104 → 0x8029E91E → 0x80234532`
(`C00002D6 → D000ABBC`) is a startup/init seeder. In normal mode, `D000C59B`
written by `0x80261482` is consumed into `D000C22C`/`D000C22D` (`0x8022C402`)
and arbitration (`0x802429D6`). Equal exit targets still do **not** guarantee
equal protection state, and physical thermal/EU6 margins require Gate F
validation; the allowlist remains empty and `260a` is retained for any build
or release.

### Names used in this report

Historical aliases `BG2_HG_EU6`, `BG2_DKG_EU6`, `CSL_DKG_EU6`,
`COMP_HG_EU6`, and `COMP_DKG_EU6` mean `260a`, `260b`, `4911`, `38a8`,
and `38aa` respectively; use the [identity table](#five-way-calibration-map)
and manifest for exact variants, labels and versions.

## Package and comparison evidence

`260b` versus `4911` reproduces all 8,393 differing address/value pairs in
the [DKG image diff](Base_vs_CS.radiff.txt), including descriptors. The
mapped `1a84` program matches the tracked public reference as well as the
four local DKG images. See [reproduction](#reproduce-the-inventory) for the
local reference path and [manifest](s55-manual-csl-evidence/transfer/static-transfer-review.json)
for the package/segment identities and hashes.

US `260c/260d`, `38ac/38ae`, `4913` are comparison controls, not EU6
donors. Of 8,141 Base-HG/DKG-equal EU6 payload bytes that differ in CSL,
8,062 repeat the same DKG Base-to-CSL values in the US. Of 4,800
Base-HG-only differences in the three-way comparison, 4,786 repeat the
exact HG/DKG values in EU6 Competition, and 4,566 in all four EU6/US pairs.
These are associations, not proof of market compatibility.

## Specific clusters

Counts below are differing bytes over the indicated whole structure or
explicit cell span, not cells. Existing XDF names and scales are hypotheses;
the cited code traces establish only conditional paths, not live activation.

| Candidate | Full-image offset and span | `BG2_HG_EU6` vs `BG2_DKG_EU6` | `BG2_DKG_EU6` vs `CSL_DKG_EU6` | Evidence and boundary |
|---|---|---:|---:|---|
| Load ceiling candidate | `0x1887B6`, 198 bytes | 0 | 160 | Same Base structure in the manual calibration; CS values change. Existing trace finds a conditional lookup and minimum, not a proven physical boost or power command. |
| Modeled torque-limit pair | `0x1A7BEE` and `0x1A7D02`, 276 bytes each | 0 | 240 each | Manual cells are raw 5,500, CS 6,500; XDF labels them `0.1 Nm`. Stateful filtering and minimum logic are traced, but operating limits and drivetrain capacity are not established. |
| Wastegate P / D / I candidates | `0x1AF1DC`, 182; `0x1AF292`, 450; `0x1AF8A4`, 338 | 0 each | 99 / 92 / 189 | Traced inside the `0x802EC220–0x802ECF30` regulator (`0x801B0924`/`0x801B092B=0`, coupled to `[a0-7528]` via `0x801B0923`); wastegate actuator envelope and Gate F bench/dyno validation remain open. |
| Compressor characteristic | `0x1AFA84`, 714 | 0 | 626 | Axis shifts matter: at the 300 common stored knots, 280 cells are equal. Same-index differences alone overstate changed operating points. |
| Main / protection ignition candidates | `0x1B541C`, 482; `0x1B3E76`, 262 | 0 each | 108 / 158 | Both `0x801B3E76` (`0x802F5EC6`) and `0x801B3D70` (`0x802F5F16`) store unconditionally before the cleared `0x801B2F7C` gate (`0` in both stocks). Final spark and Gate F knock/thermal margins remain open. |
| High coolant-target candidate | `0x18AFAE`, 18 | 0 | 10 | Entry/exit selector transitions and OS task-mode partitioning are closed offline (see [offline cooling decision](#offline-cooling-decision)); physical thermal and EU6 margins remain for Gate F. |
| Start valve-lift candidate | `0x1A1A80`, 162 | 0 | 16 | Eight cell values change at one shared XDF-labeled temperature knot. The lookup is conditional; sensor identity and start-up/emissions effects remain unverified. |
| Boost offset; eight pedal structures | `0x1A2312`, 98; `0x1A9108`, 2,704 | 0 | 0 | Stored maps match all three; `0x1A2310` changes `0 → 1` from Base to CS, so matching offset cells do not imply matching downstream behavior. |
| Manual torque-request candidates | `0x1AC63A` and `0x1ABF5A`, 154 each | 0 each | 0 each | Same stored structures, but manual selection, live mode inputs, blend state and downstream behavior remain unverified. |
| Sport / Sport+ gradient candidates | `0x1A6A48` / `0x1A6C90`, 188 each | 30 / 14 | 0 each | Manual and DKG variants differ; the corresponding `COMP_HG_EU6` and `COMP_DKG_EU6` structures exactly match `BG2_HG_EU6` and `BG2_DKG_EU6`, respectively. Preserve as manual-associated leads, not proven driver feel. |
| XDF “Rev match - 1” cells | `0x1A882E`, 180 | 102 | 0 | Internal mode `3` (Sport+) selects this table with hold clear. The matched BM3 Eco toggle changes the selector-1 sibling instead. Keep the stock-manual table and timer; see the [shift-selector trace](../driver-modes/S55_shift_selector_research.md). |
| XDF MT driver-request 3 cells | `0x1BA31E`, 256 | 72 | 0 | Competition manual/DKG cells exactly match the respective Base values. The name is unverified and surrounding gates and shared dependencies remain open. |

In a related request structure at `0x1AC6D4`, the one cell that differs
between DKG Base and CS already has the CS value in `BG2_HG_EU6`. Other cells
still differ, and a companion structure has a manual-specific axis
breakpoint. The [manual companion comparison](../driver-modes/S55_sport_torque_map_research.md#factory-manual-eu6-comparison-of-companion-structures)
records the three-way values and branch limitations.

For detailed common-knot comparisons, formulas, individual branch addresses
and limitations, see [Base vs CS](S55_CS_comparison_research.md), the
[pedal-map analysis](../driver-modes/S55_pedal_map_tables.md),
[torque/mode traces](../driver-modes/S55_sport_torque_map_research.md),
and [boost trace](../driver-modes/S55_boost_offset_research.md). The
`BG2_HG_EU6` results above extend only the spans and stored switches checked
here, not every claim in those documents.

One relevant switch difference is `0x1AE824 = 2` in `BG2_HG_EU6` and `1` in
both `BG2_DKG_EU6` and `CSL_DKG_EU6`; the adjacent override switch `0x1AE823` is `0`
in all three. The existing conditional trace uses the runtime-derived
source when the stored switch is clear. That does not prove an override
can never be active or the physical identity of the mode selector.

For gate F, BMW describes a [DKG M4 CS with a separate transmission oil cooler](https://www.press.bmwgroup.com/canada/article/detail/T0271370EN/the-new-bmw-m4-cs)
and a [manual M4 with a double-plate clutch](https://www.press.bmwgroup.com/united-kingdom/article/attachment/T0184062EN_GB/270490).
Published vehicle specifications do not establish component capacity or
interchangeability. A clean diagnostic scan is not an emissions assessment.

<details>
<summary>Historical CSL-first experiments: priority traces, proofs and tail evidence</summary>

## CSL-first manual conversion audit

<a id="tail-integrity"></a>
The full CSL-first manual conversion audit — including the priority-table
downstream trace, manual index reachability, delayed inhibit, six-way EU6
decision table, offline probes, exhaustive bounded comparison, separate
integrity tail fields, and known-manual holdout — is maintained in the
companion document [S55_manual_CS_priority_audit.md](S55_manual_CS_priority_audit.md).

## Reproduce the inventory

From the repository root, regenerate the evidence and cross-check the legacy
image diff and public reference:

```sh
python3 scripts/transfer/review_s55_transfer.py
python3 scripts/swfl/compare_s55_swfl.py bmw-ecu-archive/psdzdata/swe/swfl \
  --reference 'bmw-ecu-archive/dme_bin/xdf-companions/00001A841D2801_original.bin' \
  --radiff research/differences/Base_vs_CS.radiff.txt \
  --cross-market
```

The local original `.bin` matches the historical reference SHA-256
`54833b9029b46fdccb0985aef7d55166635510c63e00567f672db1fc80f99786`.
Only the historical audit requires the external
[pinned XDF](https://github.com/dmacpro91/BMW-XDFs/blob/54af7a610fc9df0270f4796feb16eceae36a9003/F%20series%20N55%20S55%20N13/00001A841D2801.xdf)
(SHA-256 `b613f6ab706d25887e0a39b8deb047b1a8343a0c0e9cd96f672cdf716eac3560`):

```sh
python3 scripts/transfer/audit_s55_manual_csl.py bmw-ecu-archive/psdzdata/swe/swfl --images bmw-ecu-archive/dme_bin \
  --xdf /path/to/pinned/00001A841D2801.xdf \
  --reference 'bmw-ecu-archive/dme_bin/xdf-companions/00001A841D2801_original.bin' \
  --output-dir /path/to/existing/report
```
