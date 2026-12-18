# BMW F-series GHAS / Active M Differential research

## Archived artifacts and architecture

| Role | Archived file |
| --- | --- |
| Bootloader | [`btld_00001056.bin.012_001_000`](../DME/bmw-ecu-archive/psdzdata/swe/btld/btld_00001056.bin.012_001_000) |
| Application (SWE1) | [`swfl_00001062.bin.019_000_000`](../DME/bmw-ecu-archive/psdzdata/swe/swfl/swfl_00001062.bin.019_000_000) |
| Companion calibration image (SWE2) | [`swfl_00001063.bin.019_000_000`](../DME/bmw-ecu-archive/psdzdata/swe/swfl/swfl_00001063.bin.019_000_000) |
| Coding definition | [`cafd_000007c3.caf.019_000_000`](../DME/bmw-ecu-archive/psdzdata/swe/cafd/cafd_000007c3.caf.019_000_000) |

The archive index groups the SWFLs under `HOTKEY`; the bootloader identifies
the module as GHAS. The bootloader and application use the **16-bit,
big-endian Freescale CPU12 family**, with banked addressing and S12X-style
global memory accesses. The exact MCU is unverified. Flash segments were
decoded locally in memory and examined with Radare2 (`m680x`, `cpu12`, 16-bit).
Its CPU12 decoder sometimes splits S12X extended instructions, so the
important global loads and stores were checked against the instruction bytes.
Addresses like `E8:9B76` below are a program page and a CPU-window address.

## How GHAS locks the differential

A position-controlled DC motor drives gears and a ball ramp. The ramp clamps a
multi-disc clutch between the differential housing and the right output shaft.
More clamp force raises the torque the clutch can transmit before it slips,
resisting a speed difference between the rear wheels. GHAS drives the motor
via PWM and uses two Hall sensors for position and direction feedback.

[BMW's system description](https://www.bmw-m.com/de/topics/magazine-article-pool/5-facts-about-das-aktive-m-differenzial.html)
lists drive torque, wheel speeds, steering angle, yaw rate, and other signals
as inputs. GHAS can request lock before wheelspin occurs.
[BMW F80 technical training](https://www.manualslib.com/manual/4598445/Bmw-F80.html)
also describes DSC-requested locking interventions even with the driver-facing
DSC mode switched off.

## Coding and runtime dataset selection

The application coding directory at `0xC000` defines `3000` (16 bytes),
`3001` (8 bytes), and `3002` (132 bytes). The read handler at `E0:860C` and
the length-checked update path around `E0:87C3` use this directory. The
supplied BimmerOSS rules for `000007C3` version `019_000_000` label `3000[0]`
**DSS TASC** and `3000[1]` **DSS IPM**. Both are full-byte fields, not lock
percentages. These field names and vehicle assignments were supplied by the
user; the archive's CAFD was not decrypted for this analysis.

At `E0:800D`, the application reads one selector byte through a global pointer
and dispatches to a pair of calibration pointers in flash. The larger-family
pointer is stored at `0x3450` and the smaller-family pointer at `0x3453`.
This switch establishes which maps each numeric case actually selects, but the
trace does not establish which CAFD byte drives it or what the other CAFD byte
does. Separate FDL fields do not prove independent map selection at runtime.

| Switch case | Supplied CAFD label | Larger family | Smaller family |
| --- | --- | --- | --- |
| `0x04` | F080 (non-CS) | `FA:8D62` | `FA:AC62` |
| `0x05` | F082 | `FA:90B2` | `FA:AD82` |
| `0x06` | F083 | `FA:9752` | `FA:AFC2` |
| `0x0B` | F087 (N55 M2) | `FA:9AA2` | `FA:B0E2` |
| `0x0C` | F082GTS; also selected by some CS rules | `FA:9402` | `FA:AEA2` |
| `0x0D` | F087_CP (M2 Competition) | `FA:9DF2` | `FA:B202` |
| `0x0E` | F087_CS (M2 CS) | `FA:A142` | `FA:B322` |

The larger family contains eight two-input maps and eight one-input curves;
the smaller family contains two two-input maps and four one-input curves.
The following counts compare the decoded table dimensions, breakpoints, and
cell values, not the raw flash pointers or unclassified fields.

| Comparison | Larger family: changed tables out of 16 | Smaller family: changed tables out of 6 |
| --- | ---: | ---: |
| F80 (`04`) vs. F82 (`05`) | 0 | 0 |
| N55 M2 (`0B`) vs. M2 Competition (`0D`) | 2 | 0 |
| GTS (`0C`) vs. M2 CS (`0E`) | 10 | 0 |
| M2 Competition (`0D`) vs. M2 CS (`0E`) | 10 | 0 |

**Correction to the initial comparison:** The nearby record tags were not a
reliable substitute for decoding the switch. In particular, GTS and M2 CS
do **not** select identical maps. For Competition vs. CS, the 10 changed
tables retain their breakpoints, but some output cells increase and others
decrease. None of these comparisons implies identical whole-car behavior.

## How the tables feed the clutch torque request

Offsets in this table are relative to the firmware-selected dataset base.

| Table or curve | Firmware evidence | Role in the request path |
| --- | --- | --- |
| Larger `+0x21` (7 x 5 map) | Lookup at `E8:9B76`; candidate written at `E8:A2F0` | The result is floored at zero and capped separately before contributing to candidate `0x1AF1`. |
| Larger `+0x0B` (5 x 6 map) and `+0x2C` (4 x 6 map) | Lookups at `E8:AC05` and `E8:ABEC`; candidate written at `E8:AE4F` | One branch multiplies the two outputs, then gates and limits the result before it contributes to competing candidate `0x1AF3`. |
| Larger `+0x7B` and `+0x82` (six-point curves) | Lookups at `E8:9BFF` and `E8:A0D1` | Their outputs scale or limit intermediate terms in the first request path. |
| Smaller `+0x00` and `+0x0B` (two 4 x 5 maps) | Lookups at `E8:9F55` and `E8:9C66` | Both contribute to the first request path. Their table contents match across the GTS, Competition, and CS selections examined here. |

The arbitration code compares `0x1AF1` and `0x1AF3` at `E8:9099`, then
considers another candidate and applies limits and overrides. It publishes
the resulting request at RAM `0x10F7` (`E8:9540`). The downstream actuator
routine reads it at `E7:A97A`, with alternate sources available under some
conditions. This is a request signal, not a measurement of clutch torque,
motor position, or PWM duty cycle.

### What selects the competing request's maps

At `E8:AAD5` the firmware compares the unsigned status byte at `0x10D9` with
the larger dataset's threshold at `+0x343`. Below the threshold it uses the
standalone `+0x00` map; otherwise it uses `+0x0B` times `+0x2C`. The threshold
is zero in all seven profiles above, so the standalone map cannot be selected
by this comparison. This does not bypass the other gates and limits on the
competing request.

The status comes from receive descriptor `0x53C9`. The extractor at `E9:9EC8`
reads payload byte 2 and the low nibble of byte 3 as a 12-bit value. The
normalizer at `E4:A2FD` writes through a global pointer whose low byte aliases
`0x10D9`. The communications path passes internal index `12` to a callback;
neither that index nor the descriptor address establishes the on-wire frame
ID, sender, or signal name.

The physical axes, fixed-point conversion to Nm, and roles of all changed
tables remain unverified. The static trace establishes that profile selection
can change multiple branches of the request calculation; it does not show
whether a profile locks earlier on entry or harder on exit, or what will
happen with mixed CAFD selectors.
