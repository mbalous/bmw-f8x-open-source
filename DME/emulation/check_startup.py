#!/usr/bin/env python3
"""Verify GPTA compare events and stock startup through GPTA initialization."""

import argparse
import hashlib
import os
import select
import subprocess
import time
from pathlib import Path


IMAGE = (Path(__file__).resolve().parents[1] / "bmw-ecu-archive" / "dme_bin" /
         "510_S55_BG2_EU6_DKG_254.bin")
IMAGE_SHA256 = "c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2"
REFERENCE = IMAGE.parent / "xdf-companions" / "00001A841D2801_original.bin"
REFERENCE_SHA256 = "54833b9029b46fdccb0985aef7d55166635510c63e00567f672db1fc80f99786"
FLASH_BASE = 0x80000000
ENTRY = 0x80116010
FIRST_CSA = 0x801160B6
BLOCK_INIT = 0x8009636C
SOFTWARE_RESET = 0x800BF9A4
SSC0_VECTOR = 0x800814A0
SSC0_PCP_REQUEST = 0x800C1246
SSC0_RSRC = 0xF01001F8
SSC_WAIT = 0x800DD924
SSC_WAIT_COMPLETE = 0x800DD92A
SSC_REQUEST_STATE = 0xD00040AF
SSC_RX_BUFFER = 0xD0013364
PCP43_CONTEXT = 0xF0050560
PCP43_WORDS_REMAINING = 0xF00508C8
GPTA_SETUP_CHECK = 0x800FC09E
GPTA_CALLBACK_RETURN = 0x800FC0E4
STARTUP_DISPATCH_RESUME = 0x80124B42
GPTA_READY = 0xD000417C
GPTA0_INIT_SRC = 0xF0001FAC
GPTA0_TIME = 0xF00018E8
PCP15_SAVED_PC = 0xF00501E2
PCP_GPTA_PHASE = 0xF0050E08

# Register indices in QEMU 10.2.2 target/tricore/gdbstub.c.
A0, A2, A11, LCX, FCX, PC, ICR = 16, 18, 27, 32, 33, 36, 37


class GdbStub:
    """The small subset of GDB remote packets needed over QEMU's stdio chardev."""

    def __init__(self, process, timeout):
        self.process = process
        self.timeout = timeout
        self.buffer = b""

    def receive_packet(self, label):
        deadline = time.monotonic() + self.timeout

        def receive():
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise TimeoutError(f"QEMU did not reply to GDB command {label!r}")
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                raise RuntimeError(f"QEMU exited while handling GDB command {label!r}")
            self.buffer += chunk

        while b"$" not in self.buffer:
            receive()
        _, _, self.buffer = self.buffer.partition(b"$")
        end = self.buffer.find(b"#")
        while end == -1 or len(self.buffer) < end + 3:
            receive()
            end = self.buffer.find(b"#")
        reply, _, trailer = self.buffer.partition(b"#")
        checksum, self.buffer = trailer[:2], trailer[2:]
        if int(checksum, 16) != sum(reply) & 0xFF:
            raise RuntimeError("Invalid GDB reply checksum")
        self.process.stdin.write(b"+")
        return reply.decode("ascii")

    def exchange(self, command):
        payload = command.encode("ascii")
        checksum = f"{sum(payload) & 0xFF:02x}".encode("ascii")
        self.process.stdin.write(b"$" + payload + b"#" + checksum)
        return self.receive_packet(command.partition(":")[0])

    def interrupt(self):
        self.process.stdin.write(b"\x03")
        return self.receive_packet("interrupt")

    def registers(self):
        state = bytes.fromhex(self.exchange("g"))
        if len(state) < (PC + 1) * 4 or len(state) % 4:
            raise RuntimeError("Unexpected TriCore register packet")
        return tuple(int.from_bytes(state[i:i + 4], "little") for i in range(0, len(state), 4))

    def memory(self, address, size):
        return bytes.fromhex(self.exchange(f"m{address:x},{size:x}"))

    def reach(self, address):
        breakpoint = f"1,{address:x},2"
        if self.exchange("Z" + breakpoint) != "OK":
            raise RuntimeError(f"Cannot set breakpoint at {address:#010x}")
        try:
            reason = self.exchange("c")
        except TimeoutError as error:
            try:
                self.interrupt()
                pc = f"; PC was {self.registers()[PC]:#010x}"
            except (OSError, RuntimeError, ValueError):
                pc = ""
            raise TimeoutError(f"Timed out reaching startup checkpoint {address:#010x}{pc}") from error
        registers = self.registers()
        if not reason.startswith("T05") or registers[PC] != address:
            raise RuntimeError(f"Expected PC {address:#010x}, got {registers[PC]:#010x} ({reason})")
        if self.exchange("z" + breakpoint) != "OK":
            raise RuntimeError(f"Cannot remove breakpoint at {address:#010x}")
        return registers


def qemu_command(qemu, image_path, reference_path):
    machine = "mevd17-2g,descriptor-source=" + str(reference_path).replace(",", ",,")
    return [qemu, "-M", machine, "-bios", str(image_path),
            "-display", "none", "-serial", "none", "-monitor", "none"]


def debugger_command(command):
    return [*command, "-accel", "tcg,one-insn-per-tb=on",
            "-icount", "shift=3", "-S", "-gdb", "stdio"]


def check_gpta_compare(command, timeout):
    """Check the timer boundary separately from the firmware's software-posted request."""
    qtest = [*command, "-accel", "qtest", "-qtest", "stdio", "-qtest-log", "none"]
    with subprocess.Popen(qtest, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, bufsize=1) as process:
        def exchange(request, expected=None):
            process.stdin.write(request + "\n")
            process.stdin.flush()
            if not select.select([process.stdout], [], [], timeout)[0]:
                raise TimeoutError(f"QEMU qtest timed out: {request}")
            reply = process.stdout.readline().split()
            if not reply or reply[0] != "OK":
                raise RuntimeError(f"QEMU qtest rejected {request}: {' '.join(reply)}")
            if expected is not None and (len(reply) != 2 or int(reply[1], 0) != expected):
                raise RuntimeError(f"Expected {expected:#x} from {request}, got {' '.join(reply)}")

        try:
            exchange("writel 0xf000180c 0x80e4")   # Fractional divider.
            exchange("writel 0xf00018e0 0x6e")     # GT0 free-running mode.
            exchange("writel 0xf00018e8 0xfffffe")
            exchange("writel 0xf00019f4 1")        # Match across the 24-bit wrap.
            exchange("writel 0xf00019f0 0x40a")    # GTC30 compares against GT0.
            exchange("writel 0xf0001fa8 0x419")    # Masked PCP source 25.
            exchange("clock_step 100")
            exchange("readl 0xf00018e8", 0)
            exchange("readl 0xf0001fa8", 0x419)
            exchange("clock_step 50")
            exchange("readl 0xf00018e8", 1)
            exchange("readl 0xf000181c", 0x40000000)
            exchange("readl 0xf0001fa8", 0x2419)
            # Unmask the latched event and prove delivery with a three-word
            # PCP fixture. This QEMU instance never runs TriCore firmware.
            exchange("writel 0xf0050320 0x100")    # Channel 25: PC 0, page 0x100.
            exchange("writew 0xf0060000 0x9807")   # LD.I r0, 7
            exchange("writew 0xf0060002 0x5400")   # ST.PI r0, [0]
            exchange("writew 0xf0060004 0x1100")   # EXIT with EP = 1
            exchange("writel 0xf0043f10 1")        # Enable PCP.
            exchange("readl 0xf0050100", 0)
            exchange("writeb 0xf0001fa9 0x14")     # Unmask, still routed to PCP.
            exchange("clock_step 8")
            exchange("readl 0xf0050100", 7)
            exchange("readl 0xf0050320", 0x30100)
            exchange("readl 0xf0001fa8", 0x1419)   # Acknowledged by PCP.
            exchange("writel 0xf0001818 0x40000000")
            exchange("writeb 0xf0001fa9 0x44")     # Keep TOS; clear SRR.
            exchange("readl 0xf000181c", 0)
            exchange("readl 0xf0001fa8", 0x419)
        finally:
            if process.poll() is None:
                process.kill()
    print("Verified GPTA0 GTC30 wraparound, masking and delivery to PCP", flush=True)


def check_firmware(command, image, reference, timeout):
    command = debugger_command(command)
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as process:
        try:
            gdb = GdbStub(process, timeout)
            gdb.exchange("?")
            if gdb.registers()[PC] != ENTRY:
                raise RuntimeError(f"Expected initial PC {ENTRY:#010x}")
            for offset in (0x0, 0x1FFFF0, 0x220000, 0x3FFD00):
                expected = image[offset:offset + 16]
                for base in (FLASH_BASE, 0xA0000000):
                    address = base + offset
                    if gdb.memory(address, len(expected)) != expected:
                        raise RuntimeError(f"PFlash mismatch at {address:#010x}")

            for address in (0x80018000, 0xA0018000):
                if gdb.memory(address, 32) != reference[0x18000:0x18020]:
                    raise RuntimeError(f"Startup descriptor mismatch at {address:#010x}")

            registers = gdb.reach(FIRST_CSA)
            if (registers[A0], registers[LCX], registers[FCX]) != (0xD0008E00, 0xD0002, 0xD0007):
                raise RuntimeError("Unexpected registers after stock context-save initialization")
            print(f"Reached {FIRST_CSA:#010x}: context-save area initialized", flush=True)

            gdb.reach(BLOCK_INIT)
            print("Reached 0x8009636c: stock initialization callback", flush=True)
            registers = gdb.reach(SOFTWARE_RESET)
            if (registers[4], registers[5], registers[A11]) != (0x11, 0x3026, 0x80149748):
                raise RuntimeError("Unexpected firmware reset before application initialization")
            gdb.reach(FIRST_CSA)
            if gdb.memory(0xD0018AB6, 2) != b"\x96\x69":
                raise RuntimeError("Missing retained RAM-test state after the 0x3026 reset")
            print("Reached startup again after the firmware's 0x3026 reset", flush=True)
            gdb.reach(BLOCK_INIT)

            registers = gdb.reach(SSC0_VECTOR)
            if registers[ICR] & 0x1FF != 37 or registers[A11] != 0x8011AE76:
                raise RuntimeError("Unexpected CPU context at the SSC0 interrupt vector")
            gdb.reach(SSC0_PCP_REQUEST)
            if gdb.memory(SSC0_RSRC, 4) != bytes.fromhex("2b340000"):
                raise RuntimeError("Expected SSC0 to post a service request to PCP channel 43")
            initial_pcp_context = gdb.memory(PCP43_CONTEXT, 4)

            registers = gdb.reach(SSC_WAIT)
            if gdb.memory(0xD0018DFC, 4) != bytes.fromhex("01fe0000"):
                raise RuntimeError("Unexpected block-8 startup value at 0xd0018dfc")
            if registers[A2] != SSC_REQUEST_STATE or gdb.memory(SSC_REQUEST_STATE, 1) != b"\x02":
                raise RuntimeError(f"Expected a pending SSC job at {SSC_REQUEST_STATE:#010x}")
            gdb.reach(SSC_WAIT_COMPLETE)
            if (gdb.memory(SSC_REQUEST_STATE, 1) != b"\x01" or
                gdb.memory(PCP43_WORDS_REMAINING, 4) != bytes(4) or
                gdb.memory(PCP43_CONTEXT, 4) != initial_pcp_context or
                gdb.memory(SSC_RX_BUFFER, 8) != b"\xff" * 8):
                raise RuntimeError("Unexpected PCP or receive-buffer state after the four SSC frames")
            print(f"CPU and PCP completed the first SSC job at {SSC_WAIT_COMPLETE:#010x}", flush=True)

            gdb.reach(GPTA_SETUP_CHECK)
            if (gdb.memory(GPTA_READY, 1) != b"\x01" or
                gdb.memory(GPTA0_INIT_SRC, 4) != bytes.fromhex("0f140000") or
                gdb.memory(PCP15_SAVED_PC, 2) != bytes.fromhex("0e0c") or
                gdb.memory(PCP_GPTA_PHASE, 4) != bytes.fromhex("01000000")):
                raise RuntimeError("GPTA0 initialization request did not complete on PCP channel 15")
            before = gdb.memory(GPTA0_TIME, 4)
            registers = gdb.reach(GPTA_CALLBACK_RETURN)
            if registers[A11] != STARTUP_DISPATCH_RESUME or gdb.memory(GPTA0_TIME, 4) == before:
                raise RuntimeError("GPTA callback did not return with a running global timer")
            gdb.reach(STARTUP_DISPATCH_RESUME)
            print("PASS: stock GPTA initialization returned to the startup dispatcher at 0x80124b42")
        finally:
            if process.poll() is None:
                process.kill()


def read_pinned_images(image_path, reference_path):
    image = image_path.read_bytes()
    if hashlib.sha256(image).hexdigest() != IMAGE_SHA256:
        raise ValueError(f"Expected stock Base DKG EU6 1a84/260b image: {image_path}")
    reference = reference_path.read_bytes()
    if hashlib.sha256(reference).hexdigest() != REFERENCE_SHA256:
        raise ValueError(f"Expected the original 1a84-029.040.001 XDF companion: {reference_path}")
    return image, reference


def check_startup(qemu, image_path, reference_path, timeout):
    image, reference = read_pinned_images(image_path, reference_path)
    command = qemu_command(qemu, image_path, reference_path)
    check_gpta_compare(command, timeout)
    check_firmware(command, image, reference, timeout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", required=True, help="QEMU binary built by build_qemu.sh")
    parser.add_argument("--image", type=Path, default=IMAGE)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--timeout", type=float, default=10, help="seconds per QEMU reply")
    args = parser.parse_args()
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be positive and finite")
    try:
        check_startup(args.qemu, args.image, args.reference, args.timeout)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Startup check failed: {error}\n")


if __name__ == "__main__":
    main()
