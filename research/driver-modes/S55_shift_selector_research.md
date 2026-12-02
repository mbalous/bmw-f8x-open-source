# S55 shift-related table: manual/DKG control trace

## What is established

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

Ghidra MCP confirmed the calls at `0x8029EA90`, `0x8029EAB0` and
`0x8029EAB8` in the CSL DKG analysis copy. The shared `0x802CFF2E`
routine is annotated `UpdateShiftRelatedControlCandidates`; this name does
not identify a physical rev-match signal. Both DKG imports report a read
reference from `0x802D0192` to `0x801888B2`. The table pointer at
`0x802D0174–0x802D017E` is formed by `movh.a`/`lea` even though Ghidra
lists no direct xref to `0x801A8810`. A stock `260a` payload view
confirmed the zero timer and zero sample cells. A separate sparse `260a`
and `1a84` import, built from the XML target ranges, reproduced the timer
and code bytes and left the calibration hole unreadable. Neither view
establishes how the live car enters this path.

The supplied program `1a84-029.040.001` matches the mapped program bytes
in the [previously analyzed public reference](../differences/S55_manual_CS_gap_analysis.md#package-and-comparison-evidence).
Radare2 6.2.7 decodes the path below in that reference. A call to
`0x802CFF2E` occurs at `0x8029EAB0`; the call's existence does not establish
runtime scheduling or that this path executes in the owner's car.

1. At `0x802D0000–0x802D002A`, the routine updates selector `[a0-407]`.
   If bit 4 of `[a0-403]` is set, it retains the existing selector.
   Otherwise bit 2 of `[a0-359]` selects `2`; if clear, bit 3 selects
   `0` or `1`. The relevant mode-state connection is described below;
   the physical sources of these bits are not established.
2. At `0x802D0020–0x802D002E`, the byte at `0x801A8AA6` gates the
   subsequent path. Its stored value is `1` in all ten packages inspected;
   runtime guards, writes and overlays remain qualifications.
3. At `0x802D011C–0x802D0186`, selector `0` looks up header
   `0x801A88E2`, selector `1` looks up `0x801A89B4`, and **any other
   value** looks up the manual/DKG-differing `0x801A8810`. All three calls
   use helper `0x80286C72`, with signed byte `[a0-396]` and unsigned byte
   `[a0-3233]` as the respective inputs. The first is selected or retained
   by the preceding state logic; neither input has a verified physical unit
   or signal identity.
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
5. On this branch, a halfword loaded from `0x801888B2` is used in
   conditional state/timer logic at `0x802D0192–0x802D01E0`. Its stored raw
   value is `0` in the four manual packages and `300` in the four
   Base/Competition DKG packages and both CS packages. The code can load
   it into `[a0-5956]`; a separate set of conditions can decrement that
   state when the lookup flag is zero. Its units and complete role are
   unresolved. The table and this separate value therefore form a
   **potential dependency**, not proof of an observed rev-match feature.

The common code and stored enable make this a stronger lookup-path finding
than an XDF label alone. The connection to a physical gear, clutch input,
dashboard mode, or rev-matching operation is still unproven. Other callers,
runtime values, alternate paths and overlays are not ruled out. No
transfer or modification follows from this trace.

The second lookup input `[a0-3233]` has a further **consumer**, not a
verified producer, at `0x802E7528–0x802E7584`. When `[a0+0x4B9]` is
nonzero, that code interprets byte values `129, 130, 132, 136, 144, 160`
as internal values `1, 2, 3, 4, 5, 6`; other encoded states have separate
handling. This pattern is consistent with an encoded discrete state but
does not independently identify gears. The same wrapper calls this
consumer at `0x8029EAB8`, after the shift-related routine; this order
does not prove state freshness or physical meaning.

### Connection to an internal mode selector

`[a0-359]` is the same address as `[a0-0x167]` in the
[existing mode trace](S55_sport_torque_map_research.md#link-from-the-internal-mode-selector-to-the-blend).
On its normal path, `0x802D18DE–0x802D1910` translates the internal
selector `[a0+0x485]` through `0x1A9FA4`: codes `1`, `2`, `3` produce
`2`, `0`, `1` using stored lookup bytes identical across all ten packages;
the last result sets bit 2 and the first two clear it.
The wrapper calls that producer at `0x8029EA90` and the shift-related
routine at `0x8029EAB0`, with other calls in between.

**If** bit 2 remains set through those intervening calls, the shift
routine takes its normal update rather than retaining the previous
selector, and its stored gate is used, internal mode code `3` selects
the manual/DKG-differing `0x1A8810` table. With bit 2 clear, the two
possible bit-3 values select the matching neighbor tables. This is a
conditional shared-state link, not proof of call scheduling, last-writer
status, a dashboard Sport+ mapping or physical rev matching. In
particular, no claim is made that code `3` reaches this branch in the
live car.

## Reproduce the packaged-byte checks

This checks the supplied uncompressed segment layout and ten calibration
variants; it does not read the car. Addresses below are main-segment
container offsets derived from the matching XML.

```sh
python3 - <<'PY'
from pathlib import Path

path = Path("bmw/swe/swfl")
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
with `scripts/compare_s55_swfl.py --reference ...` as described in the
[gap analysis](../differences/S55_manual_CS_gap_analysis.md#reproduce-the-inventory).
The byte checks above do not establish live operating conditions.
