# MEVD17.2.G application startup in QEMU

The `mevd17-2g` machine runs the S55 `1a84-029.040.001` application on a patched
QEMU 10.2.2 `tc1797` CPU. The smoke check runs through the first four-frame
SSC0 job and the GPTA startup callback. It stops at **`0x80124B42`** immediately
after that callback returns. The application initialization dispatcher itself
has yet to return at `0x80116322`.

## Build and run

From `DME/` with the [ECU archive initialized](../README.md#checkout):

```sh
work="${TMPDIR:-/tmp}/mevd17-qemu"
bash emulation/build_qemu.sh "$work"
python3 emulation/check_startup.py --qemu "$work/build/qemu-system-tricore"
```

The build needs a Linux C toolchain, Python 3, Ninja, GLib and zlib development
headers, `pkg-config`, `curl`, `patch`, `tar` with XZ support, and `flock`. It
checks the release archive's SHA-256, applies the TriCore interrupt patch, and
builds only `tricore-softmmu`. Set `JOBS` to change the build parallelism. The
check pins both firmware hashes, verifies GPTA compare delivery using QEMU's
qtest clock, then runs the firmware with the GDB stub over stdio. It ends with
`PASS: stock GPTA initialization returned to the startup dispatcher at 0x80124b42`.

For interactive inspection, the same board and firmware can be started paused:

```sh
base=bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin
ref=bmw-ecu-archive/dme_bin/xdf-companions/00001A841D2801_original.bin
"$work/build/qemu-system-tricore" \
  -M "mevd17-2g,descriptor-source=$ref" -bios "$base" \
  -accel tcg,one-insn-per-tb=on -icount shift=3 \
  -display none -serial none -monitor stdio -S
```

Use the QEMU monitor's `info registers`, `xp`, and `cont`, or add
`-gdb tcp:127.0.0.1:1234` to set breakpoints from a TriCore-capable debugger.
The smoke check is the bounded way to stop after GPTA initialization.

## Read-only ENET identification

From `DME/`, after building QEMU:

```sh
python3 -m emulation.serve_s55_identity --qemu "$work/build/qemu-system-tricore"
```

Point a test client at `127.0.0.1:6801`, DME address `0x12`. The listener
supports UDS `22 F1 01` (current software inventory) and `22 F1 90` (the
synthetic VIN `TESTS55EMU0000001`). For example, in a second shell from `DME/`:

```sh
python3 - <<'PY'
import socket
from scripts.active_sound.s55_did5ffd import hsfz_uds_request

with socket.create_connection(("127.0.0.1", 6801), timeout=2) as client:
    print(hsfz_uds_request(client, bytes.fromhex("22 f1 01")).hex(" "))
    print(hsfz_uds_request(client, bytes.fromhex("22 f1 90"))[3:].decode())
PY
```

The host builds the responses from a snapshot of the pinned DKG EU6 image
mapped in QEMU at application entry. The three inventory records are BTLD
`1a83-010.059.002`, program `1a84-029.040.001`, and calibration
`260b-029.040.254`, read from the documented [PFlash metadata offsets](../research/general/S55_vehicle_DME_identifiers.md#comparison-with-local-binaries).
The read-only `F101` response layout was checked against the initial
identification response in the capture; the fixture supplies its own
inventory header, empty fingerprint and synthetic VIN. Bosch PVER
`6MC2DL0B;0`, PDF p. 954, identifies `F101` as the current ECU assembly
identifier. This endpoint uses host-side HSFZ/UDS, without executing the
guest diagnostic stack. Use `--port 0` for an automatically assigned port.

## Firmware and handoff evidence

- The Base DKG EU6 image supplies the boot and application code and the
  `260b-029.040.254` calibration. Its application header word at `0x800200A0`
  points to the entry at `0x80116010`. The machine starts there with the
  application's own stack top `0xD0018AA8` as the inherited stack. This is a
  direct application handoff fixture; it does not execute the boot ROM or
  bootloader.
- The Base image has zeros in `0x80010000–0x8001FFFF`. The stock lookup at
  `0x800B9E96` starts at the type-16 table at `0x80018000`, which links to
  `0x80014000`. The original XDF companion (`260c-029.040.254`, Base Manual
  US) supplies `0x80014000–0x8001FFFF` in guest ROM only. The two images embed
  bootloader `1a83-010.059.002` and program `1a84-029.040.001` and have identical
  bytes in `0x80000000–0x8000FFFF`, `0x80020000–0x8017FBFF`, and
  `0x80220000–0x803FFBFF`. The machine checks these spans before supplying
  descriptors. The companion's calibration is outside the copied range.
- Type-16 slot 4 points to `0xC0000000` in the companion. The stock check at
  `0x8011D294` expects `0x15F90` there. The board seeds that handoff word and
  uses the corresponding 90 MHz STM rate on QEMU virtual time. At
  `0x801160B6` the smoke check verifies `A0=0xD0008E00`, `LCX=0x000D0002`,
  and `FCX=0x000D0007` from the stock context-save setup.
- The cold initialization calls `0x8009636C` and later calls the reset handler
  at `0x800BF9A4` with reason `0x3026` from `0x80149744`. The board honors
  the resulting `SWRSTCON` request and retains RAM across that reset. On the
  warm pass the smoke check sees the [block-8 default](../research/driver-modes/S55_shift_selector_research.md#coding-ram-to-selector-flags)
  `01 FE 00 00` at `0xD0018DFC`.

## Interrupt-driven SSC startup

1. The firmware sets the SSC0 error service request in software. The patched
   CPU accepts priority 37 through `BIV = 0x80081000` at `0x800814A0`.
   Interrupt entry saves an upper context and the guest handler returns by
   `RFE`.
2. The handler sets `SSC0_RSRC` for PCP channel 43 at `0x800C1244`. The
   channel context at `0xF0050560` points to `CMEM+0x0386`. The board executes
   that channel's stock instructions, transfers from the guest transmit
   buffer into the SSC0 shifter, and runs its receive continuation on each
   frame. The peripheral models the holding register and shifter separately,
   with completion timed on the QEMU virtual clock. Its input is idle-high;
   it does not simulate the responses of a connected device.
3. After the last received frame, PCP posts another CPU service request. The
   stock handler sets `0xD00040AF` from queued (`02`) to complete (`01`), so
   `0x800DD924` falls through to `0x800DD92A`. The check verifies the four
   `0xFFFF` words at `0xD0013364`, a zero PCP word count, and the restored PCP
   entry point for the next job.

## GPTA0 startup and compare delivery

- The firmware writes `0x940F` at `0x800FC080` to the GPTA0 startup SRC at
  `0xF0001FAC`. This software request is routed to PCP channel 15. The stock
  handler starts at `CMEM+0x1270`, programs GPTA0, writes phase 1 to
  `0xF0050E08` and sets `0xD000417C` to `01`. The check sees that state at
  `0x800FC09E`, then sees the callback branch past the `0x3006` reset call,
  return at `0x800FC0E4` and resume at `0x80124B42`. The follow-on software
  request at `0xF01013F0` is routed through ADC0 SRC3.
- The board models the firmware's free-running 24-bit GT0 and GTC30 compare
  mode. `FDR = 0x80E4` selects the fractional divider; the fixture's 90 MHz
  bus clock gives `90 MHz × 228 / 1024`, about 20.039 MHz. QEMU virtual time
  drives `GTTIM0` at `0xF00018E8`. At a match, GTC30 sets bit 30 in `SRSS1`
  and posts the request at `0xF0001FA8`. In the target firmware the PCP code
  at `CMEM+0x1122–0x1142` programs `GTCXR30`, clears that SRC, and then
  enables it. The qtest fixture crosses the counter wrap, verifies the
  request latches while masked, unmasks it, and observes a PCP channel
  execute before checking status clear. That compare-delivery check is
  separate from the stock startup's software-posted event.

Continuing past the checked return has reached later startup callbacks,
including `0x80092EAE`. Other GPTA cell modes, external edges, and cyclic task
execution remain outside the verified model. PCP execution is limited to the
instruction subset used by the checked startup paths; an unsupported
instruction reports the channel and CMEM offset.

The board maps cached and uncached PFlash, local and system-bus scratchpad
windows, overlay RAM, and PCP data and code RAM. Startup peripheral behavior
includes register readback, virtual timers, software reset, and SSC/GPTA
service requests. It reports accesses outside the modeled peripheral windows
with the address, width and guest PC. The mapping follows the [TC1797 linker
description](https://raw.githubusercontent.com/open-vela/prebuilts_gcc_linux_tricore/refs/heads/dev/lib/gcc/tricore-elf/11.3.1/memory-tc1797.x)
and the [TC1797 SFR map](https://github.com/christianobora/ghidra-tc1797/blob/HEAD/tc1797.pspec),
checked against addresses used by the target firmware. The scratchpad window
includes the area tested at `0xC0005A00–0xC0007AAF` by this image.
The [TC1797 data sheet](https://www.infineon.com/assets/row/public/documents/10/49/infineon-tc1797-datasheet-en.pdf),
PDF pp. 21–22, 39–40 and 52–53, describes independent CPU/PCP interrupt routing,
double-buffered SSC, and GPTA global timers and compare cells. The PCP formats
were checked against the [legacy TriCore binutils opcode table](https://github.com/volumit/package_940/blob/HEAD/binutils/opcodes/tricore-opc.c).

Bosch PVER `6MC2DL0B;0`, PDF p. 5490, documents internal RAM checks during
power-on initialization before interrupts are enabled. PDF p. 5495 describes
retained ROM-test status, and p. 6962 distinguishes startup watchdog supervision
from cyclic task deadlines. Those pages describe the 2012 build; the reset
code, checkpoints and addresses above come from the target SWFL. PDF pp.
5485–5486 specifically document PCP monitoring and name TC1797 in that build;
p. 5470 describes GPTA timebase monitoring. The board provides watchdog
register readback; watchdog deadlines and cyclic tasks are outside the
measured execution here.
