# S55 rev matching: BM3 Eco calibration and manual/DKG control trace

## What is established

**BM3 Eco Rev Match is localized to XDF “Rev match - 3”.** The
[matched M2 CS captures](#matched-bm3-m2-cs-eco-onoff-pair) show that
turning Eco off zeros the selector-1 table at `0x801A8978` in captured
program `2000`. The only other differences in the calibration download
are six bytes in two integrity words. This establishes what BM3 changes
for that toggle and which conditional firmware lookup reads it.

**Stock manual:** retain all three `260a` shift structures and their
timers. The stock program has the same dispatch pattern, but the capture
pair does not prove the physical inputs and torque output, or isolate
Sport, Sport+, or DSC OFF. See the [manual-CS question matrix](../differences/S55_manual_CS_gap_analysis.md#related-questions-current-answers-and-remaining-work).

The third-party XDF calls the 10-by-18 byte table at full-image header
`0x1A8810` “Rev match - 1”, and labels its two neighbors “Rev match - 2”
and “Rev match - 3”. These labels are **not independent proof of rev
matching**. Of the first table's 180 cells, 102 differ between the factory
manual and DKG calibrations: all are `0` in `260a`, while 102 are `1` and
78 are `0` in `260b` and `4911`. The dimensions and axes are the same.

The same byte-for-byte manual versus DKG table pair appears in the EU
Competition (`38a8`/`38aa`), US Base (`260c`/`260d`) and US Competition
(`38ac`/`38ae`) packages. The two neighboring structures at `0x1A88E2`
and `0x1A89B4` are identical to each other in all ten packages inspected,
and are identical to the first table in each DKG package. In all four
manual packages only the first table differs from the other two. US CS
`4913` also matches the EU CS DKG structures. This corroborates a
transmission-associated configuration pattern; it does not identify a live
signal, operating mode, or safe calibration change.

## Conditional path in the common program

Scope: Base Manual EU6 `260a`, Base DKG EU6 `260b`, CSL DKG EU6 `4911`
(calibrations `029.040.254`); instructions checked on the DKG references
against XML-mapped program `1a84-029.040.001`. A sparse `260a`/`1a84`
import reproduced the timer and code bytes and left the calibration hole
unmapped. Neither import is RAM or DME readback.

### Coding RAM to selector flags

| Stage | Traced instructions and conditions |
|---|---|
| Startup clear | `0x80116276` calls the clear guarded at `0x800BF66A–6B8`. Its first descriptor at `0x80040100` clears `[D0018B10,D001F000)`, including `D0018DFC`. The earlier bulk clear at `0x801161DA–F6` is separate and does not reach that word. |
| Nonzero stock writer | Startup callback `0x8009636C` calls `0x800EF3EE` at `0x800963FC`. Block 8 (`0x800363A4`, 20-byte records) has flags `0xA323`, RAM offset `0x2B4` and length `0x70`, covering `[D0018DC4,D0018E34)`. The indirect block reader at `0x800EF486` takes that destination; if it returns `12`, `0x800EF4A4` dispatches to `0x800EF4BC`. With default offset `+0x394` valid, the copy at `0x800EF542 → 0x800C1302` writes stock flash `0x80034830…489F` to the RAM span. At block offset `0x38`, bytes `01 FE 00 00` give low word `FE01` at `D0018DFC`, **not** `FB04`/`F708`. The other stored default has the same four bytes. |
| Type seed | `0x8033D938` reads pointer `0x800365AC = D0018B10`, offset `+0x2EC`. Low words `FB04`/`F708` seed `C0003E3C/3E3D` with `04/FB` or `08/F7`; otherwise `01/FE`. `0x8033D97C/992` mirrors type bits 2/3 to `D000076C` bits 3/4. `0x8033E2E0–E30E` compares the pair with the source, not a coding write. |
| Reclassify or override | At `0x8012ED90`, type `1`, debounced `D0002F1E == 0`, and indexed checks 231/232 allow reclassification. Selected `[a0-0x525E/-0x525D] & 0x0E` equal to `0`/`2`/other gives `4`/`8`/`1` and refreshes the mirror. Four increments then a fifth true sample set `C0004EA8` from clear. At `0x8012EF44`, `D0000B17.bit0 && C0004EA8` resets type/complement to `01/FE` without refreshing the mirror. |
| Publish | `0x80354CBA` packs `D0000A7E.bit2` into bit 1 and mirror bits 3/4 into bits 28/29, publishing `D0009DDC` at `0x80354F38`. `0x803550E2` rebuilds `D001C1B0` only if `D0000A95.bit7`, using the same sources for bits 1/29 but `type == 4` for bit 28; either way it publishes that word at `0x803553A8`. The `st.t` bytes `d5 d2 be 90` at `0x80363278` touch `D0000A7E.bit2`; Ghidra and radare2 6.2.7 disagree on the value (`0` vs `1`). |
| Unpack | `0x802EA452–49C` extracts bits 28/29 to `[a0+0x4B7/8]`; `[a0+0x4B9] = !(bit1 \|\| bit28 \|\| bit29)`. `0x802B46E4` also reads the word, but the inspected path uses bits 22/2. |

**Startup order:** the call at `0x8011631E` passes descriptor `0x80060790`
to `0x80124B8E`; `0x80124CD0–D08` installs its first word (`0x80062534`)
in the callback cursor, and `0x80124C04–1C` walks it using `calli`.
Entries `0x8006256C`, `0x800626C0`, `0x8006280C` run block initialization,
type seed and the gated packer in that order on normal traversal.
For block 8, flag bits 10–12 select backend 0 (`0x80034478 → 0x800ED1A2`).
Its phase-2 call at `0x800ED21C` reaches `0x800EE208`, which can copy
from sector staging at `D0011B8C` into the caller's block RAM. The byte
loop at `0x800EE250` covers the coding word on the single-chunk path.
The queue at `0x80095CEC` separately supports indirect stores into block 8:
state `20` stages job data, then descriptor bit 0 and offset/length decide
the copy to block RAM. Neither path establishes a specific persisted or
queued `FB04`/`F708` payload. Callback order does not
guarantee the packer rebuilt its word or prove freshness in later tasks.

`0x800FF71C` seeds the two reclassification source bytes with `0x0F`.
Copies from `[a0-0x4EF7/-0x4EF6]` occur at `0x800B7832–7842`,
`0x800B8A9A`, `0x800B9AEC`; the reverse copy is `0x800B5726–573C`.
`0x8030DBB4` qualifies input byte 4 bit 6 to update `D0000B17.bit0`
via `0x803683E8/E2`; `0x80368934` can clear it when `C00043E9` reaches
20 (21st invocation from zero with the bit continuously set).

**Stale-state counterexample:** after `4 → 1` without mirror refresh,
packer one can publish bit 28 set, packer two can clear it on rebuild,
and packer two with rebuild disabled can retain the previous bit. With
bits 1/29 clear this flips `+4B9` and EU6 priority bit 4 in opposite
directions. The stock `260a` label cannot select a row in RAM.

### Connection to an internal mode selector

`0x80232B10` seeds `[a0+0x485]` from `0x801AE825` (stored `1`).
`0x802E8C12` cycles, resets, or overrides it via the
[mode controls](S55_sport_torque_map_research.md#further-upstream-internal-mode-selector-controls).
`0x802D18DE` reads it with `ld.bu`, so `0x802D18F0` testing bit 15
cannot take the bypass on that entry path. The `0x801A9FA4` lookup
maps `1/2/3 → 2/0/1`; `0x802D1910` stores whether the result is `1`
in bit 2 of `[a0-359]`. The distinct conditional bit-3 path stores
at `0x802D19AA`. This byte is not the boost pending/active code or
the shift selector.

Wrapper `0x8029EA76` calls the mode producer at `0x8029EA90`, then
`0x802D7F34`, `0x802D6C14`, `0x802CA0C8`, `0x802CFAE2`, `0x802CB9DE`,
`0x802C648E`, `0x802D44E4` in order (`0x8029EA94–AAC`). In these calls,
the inspected direct accesses at `0x802CFB24/2C`, `0x802CFCCE/CD2`,
and `0x802C6674/82` read the status byte. The fourth call **does**
write the shift hold bit at `0x802CFDE8`: `[a0-522].bit0` reloads
byte `[a0-382]` to `1` and sets hold; otherwise a nonzero old
counter decrements and sets hold for that invocation, even at `1 → 0`.
Otherwise hold clears. Nested or asynchronous writers are not excluded.

### Shift dispatch and consumers

With `a0 = D0008E00`, `[a0-3233]` is `D000815F`. The first startup clear
descriptor (`0x800400D8`, `[D0000020,D0018AB0)`) zeroes it and the
four-byte priority pointer slot `D0007394..7397`. Both later byte stores
(`0x80138EDA`, `0x80351028`) copy `D0003BAA` unchanged. The stock table
directory starts at `0x80049544` with 48-byte records. Record `0x1E`
(`0x80049AE4`) points at `+0x18` to `0x8004B234`; entry 10 (12-byte
stride) points to the 40-byte record at `0x8004E3E4`. Its first words
are `D0003BA0` and `0x325` (source byte would be at buffer `+0xA`).
The similarly addressed stores at `0x80114CBC` and `0x803790F2` write
`C0003BAA`, not the traced source `D0003BAA`. Dispatch and the actual
buffer writer remain unproven.

Two registered call sequences bound publication vs. consumption:

| Task entry pointer | Observed order on the relevant path |
|---|---|
| `0x80062CB4 → 0x80082492` | `0x80082676 → 0x80350EFE` reaches the `0x80138EDA` copy if `D0000ACC.bit0` is set, otherwise the `0x80351028` copy. Then `0x80082712 → 0x8036C1FA` and `0x80082746 → 0x8036C332` enter the unpack and shift wrappers respectively if `D0000ACC.bit0 && !D0000A25.bit0` at each check. |
| `0x80061574 → 0x80082B0A` | In the straight-line call list, `0x80082C6A` copies via `0x80350DF2 → 0x80138D12`; then `0x80082D26` and `0x80082DF2` lead via `0x8036C126/15A` to unpack and shift respectively. This is order within one invocation when calls return, not proof of scheduling between tasks. |

1. `0x802305D4` initializes `[a0-407] = 0` at `0x802306B8` and
   clears `[a0-403]` bits 0/2/4 at `0x8023065C`. At `0x8029EAB0`
   the wrapper calls `0x802CFF2E`. Its `0x802D0000–2A` retains the
   selector if `[a0-403].bit4`; otherwise bit 2 of `[a0-359]` selects
   `2`, or bit 3 selects `0/1`. Thus mode code `3` selects `2` only
   if the mapped status survives and hold is clear.
2. At `0x802D0020–0x802D002E`, the byte at `0x801A8AA6` gates the
   subsequent path. Its stored value is `1` in all ten packages inspected;
   runtime guards, writes and overlays remain qualifications.
3. At `0x802D011C–0x802D0186`, selector `0` looks up header
   `0x801A88E2`, selector `1` looks up `0x801A89B4`, and **any other
   value** looks up the manual/DKG-differing `0x801A8810`. All three calls
   use helper `0x80286C72`, with signed byte `[a0-396]` and unsigned byte
   `[a0-3233]`. At `0x802D0032–00D4`, the first input updates from
   `[a0+0x3DE]` or retains its old value under the hold/countdown checks.
   The `0x801A8810` pointer is formed by `movh.a`/`lea`
   at `0x802D0174–7E`, even without a direct xref.
4. The helper uses signed-byte and unsigned-byte axis searches
   (`0x80288EC6` and `0x80288D0A`) followed by unsigned byte
   interpolation (`0x80287BB0`). At `0x802D018A`, the returned value is
   converted to a nonzero/zero flag. For the stored manual first table,
   all cells are zero, so an ordinary in-bounds lookup of that table
   returns zero. In the DKG first table, some stored cells are one; for
   example, the shared first-axis knot `0` and second-axis knot `1` has
   raw cell `1` rather than `0`. Interpolation and integer rounding matter
   between knots. The first axis includes duplicate endpoint `8`; do not
   infer separate physical states from that duplication.
5. Each branch selects its own unsigned timer halfword: selectors `0`,
   `1` and other use `0x801888B4`, `0x801888B6` and `0x801888B2`,
   respectively. The common load is at `0x802D0192`; the first two
   halfwords are zero in all five EU6 controls checked. For `0x801888B2`,
   the stored raw
   value is `0` in the four manual packages and `300` in the four
   Base/Competition DKG packages and both CS packages. The code can load
   it into `[a0-5956]`; a separate set of conditions can decrement that
   state when the lookup flag is zero. Its units and complete role are
   unresolved. The table and this separate value therefore form a
   **potential dependency**, not proof of an observed rev-match feature.

The wrapper next calls `0x802D2D32` at `0x8029EAB4` and `0x802E74F4`
at `0x8029EAB8`. The latter skips `0x802E7528` if `+4B9 == 0`;
otherwise it maps `[a0-3233]` values `129/130/132/136/144/160` to
`1..6`. `0x802A1CFC` is another read, not a producer. `+4B9` also
selects the [torque table pairs](S55_sport_torque_map_research.md#selector-and-blend-state-producers)
and gates the priority index override at `0x802CBA32`. In the checked EU6
objects, priority **table selector bit 4** is `bool(+4B7 || +4B8)`,
not `+4B9`; its [enable latch](../differences/S55_manual_CS_priority_audit.md#manual-index-reachability-conditional-code-paths-not-gear-labels)
is a separate predicate. `0x802CCF10/16` loads `D0007394`; `0x802CCF14`
stores **one byte through the pointer**, not into the slot. Reset writes
zero, set writes one, and hold reads the old pointed byte.

Bounded Ghidra instruction replay checked stale-mirror set, retained word,
and rebuilt bit clear; all eight combinations of bits 1/28/29; six shift
hold/update cases (including `1 → 0` expiry); and `0xFF` falling through
the mode bit-15 test. It also checked the first bulk clear's span, both
encoded byte copies, the block-8 fallback copy, and that six latch cases
change or retain the pointed byte without changing the supplied pointer.
These are bounded inputs, not a scheduler replay.

**Remaining edges:** identify the persisted source or job, if any, for
`FB04`/`F708`; resolve what writes `D0003BAA` (start at the
`D0003BA0` buffer descriptor); find the first **nonzero** store to
`D0007394` and prove it precedes latch use; resolve cross-task freshness.
The Base project scan covered 693,970 defined instructions for these
selector offsets, overlapping `a0` stores, direct xrefs and RAM alias
literals. It does not exclude register-computed stores or untraced copies.
The traced input bytes, hold and selector do not identify a physical gear,
clutch, dashboard mode, or rev-matching operation. No transfer follows.

### Type-gated calibration bank

A separate consumer, `0x800BAB02`, uses the **current** `C0003E3C` type,
not the packed mirror. On the inspected branch, `C0003E4C == 1` takes
precedence and uses the bank at `0x801D91B1`; otherwise type `4/8` uses
`0x801D91A6`, and other types use `0x801D919B`. These addresses resolve
from default `a9+0x7AC → 0x801D90FE`; for signed index `0..9`, the
loads are at `0x800BAB82`, `0x800BABD2` and `0x800BAC10`. A negative
index uses the byte before the bank; `10` or higher uses its last cell.
The selected byte scales a signed halfword
before the saturated result is stored to `C0003762`.

At index `1` the latter two banks give `1` and `2` in all five stocks;
the priority bank gives `1` in `260a` and `3` in `4911` (`0x801D91B2`).
With supplied signed input `320` and addend `100`, the CSL instruction
slice gives `130` on the priority branch, versus `110` for type `4/8`
and `120` for type `1` when that gate is clear. This closes a Gate A
reader, not the live dispatch or gate source. The encoded shift input,
type and this separate byte gate are not interchangeable.

## Captured BM3 program and rev-match candidates

Each of the three later map-flash captures contains only two downloads:
calibration payload (`0x80180000`, `0x7FC00` bytes in 128 blocks) and its
descriptor (`0x801FFD00`, `0x300` bytes in one block). The reassembled
transfer bodies match their named `.calibration.bin` companions byte for
byte, including the Eco-off capture. The DME acknowledges every block and
transfer exit and returns `71 01 02 02 00` for the calibration verification
routine in each capture. The earlier `bm3unlock_flash_cs.pcapng` contains
all four program segments at the targets used in the stock `1a84` manifest.
Its program descriptor at `0x803FFD00` starts with
`08 00 00 20 00 1E 00 01` (`00002000-030.000.001`) and includes `PST`
and `6MC9ECCB`. This establishes a captured program with that ID, not
its OEM provenance, nor current ECU readback. The transmitted program
differs from stock `1a84`; the later captures do not rewrite it.

| Captured program target | Bytes | Same-offset differences vs `1a84` |
|---|---:|---:|
| `0x80020000` | `0x15FC00` | 911,741 |
| `0x8017FD00` | `0x300` | 0 |
| `0x80220000` | `0x1DFC00` | 1,383,363 |
| `0x803FFD00` | `0x300` | 142 |

Radare2 6.2.7 disassembly and Ghidra 12.2 decompilation confirm the
homologous shift function at `0x802CFC1A` (call at `0x8029E79C`).
The selector byte moved from `[a0-407]` to `[a0-423]`; on the captured
path, hold retains it and otherwise bit 2 of `[a0-375]` selects `2`
or bit 3 selects `0/1`. `0x802D15B0` produces those flags before the
shift function. The shared mode lookup is relocated to `0x801A9F68`,
and its stored mapping is the same as stock (`1/2/3 → 2/0/1`).
Bit 2 tests for lookup result `1`; bit 3 comes from a distinct gated
path through `[a0-373]`. With hold clear and a current internal mode
code `3` (firmware Sport, in-car Sport+), the mode lookup result is `1`,
bit 2 wins, and selector `2` uses XDF table 1. This assigns the lookup
branch for that internal mode; the captures do not isolate the Sport+
checkbox.

The alternate bit is bounded more precisely by the captured
`0x802D15EA–0x802D167C` instruction slice. Let `R` be the internal
mode lookup result, `F` bit 0 of `D000BC7B`, and `Q` the qualifier:
`[a0-3080].bit0` when both `[a0+0x4A9]` and calibration byte
`0x801A90C6` are zero; otherwise a signed comparison
`[D000AC46] >= [0x801888F0]`. Then bit 3 is
`((R == 2) || F) && !Q`. The gate and threshold store raw `0` and `7000`
in all four captures and in the corresponding `260a` fields. The
stock routine reads the equivalent external bit from `D000BC9D`.

| Internal mode / in-car setting | Mode lookup result | Shift selector with hold clear |
|---|---:|---|
| `1` Eco / Efficient | `2` | `1` if `Q` is clear, else `0` |
| `2` Comfort / Sport | `0` | `1` if `F` is set and `Q` is clear, else `0` |
| `3` Sport / Sport+ | `1` | `2`, regardless of `F` or `Q` |

This explains how an alternate input can redirect a lookup without a
fourth table. A bounded scan for direct and nearby address-forming
instructions found the reads but did not identify a writer for `F`.
An indirect writer or a copy into the containing RAM block is not
excluded. `F` is not established to be a DSC signal. By itself it only
redirects the selector in mode `2` among these three modes, so this read
of `F` is not a rev-match enable gate across all engine modes.

The captured routine reads gate `0x801A8A6A` (stored `1`) and dispatches
at `0x802CFE08–0x802CFE12`. It passes a signed input from `[a0-412]` and
an unsigned input from `[a0-3249]` to the lookup at `0x8028695E`; the
lookup result is reduced to a nonzero flag. The common `ld.hu` at
`0x802CFE7E` reads a per-branch timer. It can reload `[a0-5972]` or,
under separate guards including a zero lookup result, decrement its
previous nonzero value. These are control inputs, not an engine-speed
command or proof of a physical rev match.

The [Ghidra instruction replay](../../ghidra_scripts/S55ShiftSelectorProbe.java)
passed 60 cases per program. It crosses the three possible lookup
results with both supplied flag and qualifier values, and with hold
clear or retaining `0`, `1`, `2`, or `255`. It checks the stored selector,
the lookup branch and signed/unsigned arguments, and the per-branch
timer pointer. The replay stops at the lookup and does not model its
consumer, scheduling, or the physical identity of the supplied flags.

| Internal selector | Stock table / timer target | Captured program table / timer target | Unlock CS | Later CS, all ON | M2 CS, all ON | M2 CS, Eco OFF |
|---|---|---|---:|---:|---:|---:|
| `0` (XDF “Rev match - 2”) | `0x801A88E2` / `0x801888B4` | `0x801A88A6` / `0x80188890` | 0 | 102 | 102 | 102 |
| `1` (XDF “Rev match - 3”) | `0x801A89B4` / `0x801888B6` | `0x801A8978` / `0x80188892` | 102 | 102 | 102 | **0** |
| other, normally `2` (XDF “Rev match - 1”) | `0x801A8810` / `0x801888B2` | `0x801A87D4` / `0x8018888E` | 102 | 102 | 102 | 102 |

The last four columns count nonzero cells out of 180. The axes are
identical across the four captures; all three timer words are raw zero.
The unlock versus later CS comparison singles out selector `0` among the
three tables, but 835 other payload bytes differ and there is no unlock
configuration screenshot. It does not isolate the in-car Sport toggle.

The same selector also chooses three unsigned thresholds at
`0x802D01F0–0x802D0214` in the captured code: `0x801A8A71` for `0`,
`0x801A8A72` for `1`, and `0x801A8A70` otherwise. The selected byte is
compared against `[a0-5976]` at `0x802D0228`, under a status-bit and a
nonzero-counter guard, before an inverted result is stored in bit 1.
All four captures and stock `260a` give `99, 99, 0` in selector order;
stock DKG gives `99, 99, 99`. This is a separate manual-like difference,
not the fourth UI toggle.

### Matched BM3 M2 CS Eco ON/OFF pair

Compare [`bm3m2csflash-same-revmatch.pcapng`](../../bmw-ecu-archive/bootmod3_dumps/bm3m2csflash-same-revmatch.pcapng)
(Eco ON) with
[`bm3m2csflash-same-revmatch-no-revmatch-in-eco.pcapng`](../../bmw-ecu-archive/bootmod3_dumps/bm3m2csflash-same-revmatch-no-revmatch-in-eco.pcapng)
(Eco OFF). The companion [ON](../../bmw-ecu-archive/bootmod3_dumps/bm3m2csflash-same-revmatch.pcapng.config.png)
and [OFF](../../bmw-ecu-archive/bootmod3_dumps/bm3m2csflash-same-revmatch-no-revmatch-in-eco.pcapng.config.png)
screenshots differ only in the displayed **Rev Match (Eco)** option.
Sport, Sport+, and DSC OFF remain ON, and the other seven displayed
settings match. The two downloads differ at exactly 108 bytes:

| Object | Calibration file offset(s) | DME address(es) | Eco ON → OFF |
|---|---|---|---|
| Selector-1 table, XDF “Rev match - 3” | Header `0x028978`, cells `0x028996–0x028A49` | Header `0x801A8978`, cells `0x801A8996–0x801A8A49` | All 102 `01` cells become `00`; 78 existing zeros and both axes stay the same |
| First main-payload integrity word | `0x07FB78–0x07FB7B` | `0x801FFB78–0x801FFB7B` | `41 03 89 6C` → `2D 48 04 D8` |
| Final main-payload integrity word | `0x07FBFC–0x07FBFF` | `0x801FFBFC–0x801FFBFF` | `7C ED 44 8C` → `4A 6E 44 8C` (two bytes differ) |

The descriptor, other two tables, timers, thresholds and shared table
gate are byte-identical. The two tail words follow the same CRC and sum
patterns as the [stock tail words](../differences/S55_manual_CS_priority_audit.md#numerical-tail-patterns-across-all-15-packages),
with different CRC residues: both BM3 payloads give CRC-32 `0xA98C22B4`
through the first word (stock `0xBC504CA5`) and `0xF21D0BDC` before the
final word. In each, the preceding unsigned little-endian halfword sum
plus the stored final word is `0xD01FE500` modulo `2^32`. These invariants
also hold in the unlock and later CS downloads. The DME requests after
the final transfer exit write identical payloads to DIDs `F190`, `3320`,
`3350`, `3351`, and `37FE` in all four captures; each write receives a
positive response.

The selector-1 branch forms `0x801A8978` at `0x802CFE4A` and calls the
lookup at `0x802CFE52`, then tests the return for nonzero at `0x802CFE56`.
A bounded Ghidra 12.2 replay ran that dispatch and the following latch
and timer checks (`0x802CFE08` to `0x802CFECE`) against both transmitted
tables. At raw knots `(0, 1)` and `(1, 2)`, the lookup flag changes from
`1` to `0`; at `(0, 48)` and `(1, 1)`, it stays zero. With `d8 = 0`,
`[a0-2966].bit2` set, `[a0-417].bit3` clear, and the latch initially
clear, the `1 → 0` change leaves `[a0-410].bit1` clear instead of
setting it and decrements a supplied timer `[a0-5972]` from `3` to `2`
instead of holding it at `3`.

With all 180 cells zero, the OFF table yields zero for every ordinary
lookup of that table. Eco can still route to selector `0` when `Q` is set,
and hold can retain a previous selector. The replay uses supplied inputs
and guards; it does not identify the signals or show a change in RPM or
torque on the car.

### Bosch names and remaining modes

The Bosch PVER `6MC2DL0B;0` names `Mdk_anschl_reg` as the RPM-matching
controller's output torque, `SwSABMW_tqNGovrMt` as the manual controller's
requested torque, and `SwSABMW_IncIntvFolNGovrMt` as its enable flag
(PDF pp. 6909–6910). `FID_BMW_MDNREGSENS` is the `INHIBIT_ONLY`
function ID 96 for RPM-matching enable (pp. 1950, 1974). None of these
PVER entries identifies the lookup axes or the corresponding `2000` RAM
signals.

A [Bimmerpost post](https://f80.bimmerpost.com/forums/showthread/1533646/rev-match-enabled-in-sport-beginning-july-2018-production-update-confirmed?p=24425657)
names `KF_GANGSOLLFREIG_SPORT` and `KL_ENA_NREG_DSC`; neither exact symbol
was found in this PVER. `KF_GANGSOLLFREIG_SPORT` is a plausible name for
the Sport+ branch's 2D enable table (stock `0x801A8810`, captured
`0x801A87D4`), given the mode dispatch and the controlled Eco result for
its sibling. The name and Sport+ checkbox mapping remain unverified.
The inspected dispatch has three table pointers; neither the DSC-dependent
curve nor the location of the DSC OFF override is established. Matched
single-toggle pairs are still missing for Sport, Sport+, and DSC OFF.

To reproduce capture results, reassemble client-to-port-6801 TCP payloads
by sequence number (large offloaded packets in these captures have zero
IPv4 total length). Parse the ENET length and UDS download/transfer/exit
records; verify serial block counters and requested sizes before comparing
the bodies. The captured program descriptor SHA-256 is
`0fc4bd32dcbbf9ddeba0dfa4c726d4ef088f916ed451df5f9d08158c74464cf5`.
The earlier capture SHA-256 is
`c14c954947d54f81f6b4ba1887d07649fcf63e0fca179e95d21e9a29759d22ba`.
Use an analysis-only import of the program at the recorded targets.
The stock addresses can be inspected with `pD` in Radare2 or by opening
`Stock260aMapped.hex` in the saved Ghidra project; use
[`S55ShiftSelectorAnnotations.java`](../../ghidra_scripts/S55ShiftSelectorAnnotations.java)
to replay the instruction-guarded names and bookmarks. Neither analysis
is a recommendation to flash or to copy these values.

## Reproduce the Eco-toggle byte comparison

From the repository root, using the capture-matched calibration companions:

```sh
python3 - <<'PY'
from pathlib import Path
from scripts.swfl.validate_s55_tail_fields import MAIN_SIZE, validate_main

root = Path('bmw-ecu-archive/bootmod3_dumps')
stem = 'bm3m2csflash-same-revmatch'
on = (root / f'{stem}.calibration.bin').read_bytes()
off = (root / f'{stem}-no-revmatch-in-eco.calibration.bin').read_bytes()
assert len(on) == len(off) == MAIN_SIZE + 0x300

table = 0x028978
start, end = table + 30, table + 210
assert on[table:start] == off[table:start]
assert on[table:table + 2] == bytes((10, 18))
assert on[start:end].count(1) == 102 and on[start:end].count(0) == 78
assert off[start:end] == bytes(180)
changed = {i for i, (a, b) in enumerate(zip(on, off)) if a != b}
cells = {i for i in range(start, end) if on[i] == 1}
assert changed == cells | set(range(0x07FB78, 0x07FB7C)) | {0x07FBFC, 0x07FBFD}

for dump in (on, off):
    result = validate_main(dump[:MAIN_SIZE])
    assert result['crc_through_first'] == '0xA98C22B4'
    assert result['crc_before_final'] == '0xF21D0BDC'
    assert result['sum_plus_final'] == '0xD01FE500'
print('Eco ON/OFF: 102 table cells and six integrity bytes verified.')
PY
```

## Reproduce the packaged-byte checks

This checks the supplied uncompressed segment layout and ten calibration
variants offline. Addresses below are main-segment
container offsets derived from the matching XML.

```sh
python3 - <<'PY'
from pathlib import Path

path = Path("bmw-ecu-archive/psdzdata/swe/swfl")
ids = ("260a", "260b", "4911", "38a8", "38aa",
       "260c", "260d", "4913", "38ac", "38ae")
data = {i: (path / f"swfl_0000{i}.bin.029_040_254").read_bytes()
        for i in ids}
manual = ("260a", "38a8", "260c", "38ac")
dkg = ("260b", "4911", "38aa", "260d", "4913", "38ae")

def span(i, offset, length):
    return data[i][offset - 0x180000:offset - 0x180000 + length]

tables = (0x1A8810, 0x1A88E2, 0x1A89B4)
for i in ids:
    first, second, third = (span(i, offset, 210) for offset in tables)
    assert first[:30] == second[:30] == third[:30]
    assert first[:2] == bytes((10, 18))
    assert second == third
    assert span(i, 0x1A8AA6, 1) == b"\x01"
    assert span(i, 0x1A9FA4, 34) == bytes((16, 0, *range(16), 0, 2, 0, 1, *([0] * 12)))
    assert int.from_bytes(span(i, 0x1888B2, 2), "little") == (0 if i in manual else 300)
    assert first[30:].count(1) == (0 if i in manual else 102)
    assert all(v in (0, 1) for v in first[30:])
    assert (first == second) == (i in dkg)
assert all(span(i, tables[0], 210) == span("260a", tables[0], 210) for i in manual)
assert all(span(i, tables[0], 210) == span("260b", tables[0], 210) for i in dkg)
print("Ten factory packages: shift structures, gate and timer verified.")
PY
```

The `1a84` package's mapped program/reference equality can be reproduced
with `scripts/swfl/compare_s55_swfl.py --reference ...` as described in the
[gap analysis](../differences/S55_manual_CS_gap_analysis.md#reproduce-the-inventory).
The byte checks above do not establish live operating conditions.
