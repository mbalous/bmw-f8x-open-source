#!/usr/bin/env python3
"""Verify bounded stock state-3 arithmetic on an independent TriCore emulator."""

import argparse
import hashlib
import json
import re
import select
import struct
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / "bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin"
IMAGE_HASH = "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89"
LOAD = 0x80000000
MASK = 0xFFFFFFFF


def load_register(register, value):
    # MOVH + signed ADDI: compensate for the sign of the low halfword.
    high = ((value + 0x8000) >> 16) & 0xFFFF
    low = value & 0xFFFF
    return struct.pack("<II", 0x7B | high << 12 | register << 28,
                       0x1B | register << 8 | low << 12 | register << 28)


def execute(qemu, code):
    with tempfile.TemporaryDirectory(prefix="s55-state3-") as directory:
        fixture = Path(directory) / "probe.bin"
        fixture.write_bytes(code + b"\x3c\x00")  # j to itself; check the PC before reading results.
        with subprocess.Popen([
            qemu, "-M", "tricore_testboard", "-cpu", "tc1797",
            "-display", "none", "-serial", "none", "-monitor", "none", "-S",
            "-qmp", "stdio", "-device", f"loader,file={fixture},addr={LOAD},cpu-num=0,force-raw=on",
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as process:
            try:
                # QMP over a pipe has no read timeout; poll the descriptor for each response.
                def receive():
                    if not select.select([process.stdout], [], [], 5)[0]:
                        raise TimeoutError("Timed out waiting for QEMU")
                    line = process.stdout.readline()
                    if not line:
                        raise RuntimeError("QEMU closed its monitor")
                    return json.loads(line)

                def call(name, **arguments):
                    process.stdin.write(json.dumps({"execute": name, "arguments": arguments}).encode() + b"\n")
                    process.stdin.flush()
                    while True:
                        reply = receive()
                        if "error" in reply:
                            raise RuntimeError(reply["error"])
                        if "return" in reply:
                            return reply["return"]

                receive()
                call("qmp_capabilities")
                call("cont")
                expected_pc = f"PC: {LOAD + len(code):08x}"
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    state = call("human-monitor-command", **{"command-line": "info registers"})
                    if expected_pc in state:
                        break
                    time.sleep(0.01)
                else:
                    raise RuntimeError(f"Fixture did not reach {expected_pc}")
                match = re.search(r"GPR D00: ((?:[0-9a-f]{8} ){3}[0-9a-f]{8})", state)
                if match is None:
                    raise RuntimeError(f"Missing fixture registers:\n{state}")
                return tuple(int(word, 16) for word in match[1].split())
            finally:
                if process.poll() is None:
                    process.kill()


def trunc_div(numerator, divisor):
    quotient = abs(numerator) // divisor
    return -quotient if numerator < 0 else quotient


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", default="qemu-system-tricore")
    args = parser.parse_args()
    image = IMAGE.read_bytes()
    if hashlib.sha256(image).hexdigest() != IMAGE_HASH:
        raise ValueError("Expected the pinned stock CSL full image")
    mul = image[0x2CD86C:0x2CD870]
    fragment = image[0x2CD83A:0x2CD884]
    companion = image[0x2CD92E:0x2CD944]
    for lhs, rhs in ((10000, 0x51EB851F), (-10000, 0x51EB851F), (65536, 65536),
                     (-0x80000000, -1), (-0x80000000, 0x7FFFFFFF)):
        low, high, _, _ = execute(args.qemu, load_register(2, lhs) + load_register(0, rhs) + mul)
        expected = ((lhs * rhs) & MASK, ((lhs * rhs) >> 32) & MASK)
        if (low, high) != expected:
            raise AssertionError((lhs, rhs, (low, high), expected))
        print(f"MUL {lhs} * {rhs}: d1:d0={high:08x}:{low:08x}")

    # The slice starts after the preceding scale; supply its d1 and the sign
    # of its adjusted numerator in d15 (used only by the zero-divisor path).
    vectors = ((10000, 1), (-10000, 1), (-199, 0), (199, 0), (0, 0),
               (299, 3), (300, 3), (-299, 3), (-300, 3), (3276799, 0),
               (3276800, 0), (-3276899, 0), (-3276900, 0), (0x7FFFFFFF, 0xFFFF))
    for numerator, divisor in vectors:
        fixture = (load_register(1, numerator) + load_register(0, divisor) +
                   load_register(15, -1 if numerator < 0 else 0))
        d0, _, _, saturated = execute(args.qemu, fixture + fragment + b"\x02\xf3")
        # Copy d15 after SAT.H so both outputs are in the first register group.
        expected = trunc_div(trunc_div(numerator, divisor or 1), 100)
        clipped = max(-32768, min(32767, expected))
        if (d0, saturated) != (expected & MASK, clipped & MASK):
            raise AssertionError((numerator, divisor, (d0, saturated), (expected, clipped)))
        print(f"state 3 numerator={numerator} divisor={divisor}: d0={expected} d15={clipped}")
    for product in (0, 624, 625, -624, -625, -0x80000000, 0x7FFFFFFF):
        d0, _, _, _ = execute(args.qemu, load_register(3, product) + companion)
        expected = trunc_div(product, 625)
        if d0 != expected & MASK:
            raise AssertionError((product, d0, expected))
        print(f"state 3 companion product={product}: d0={expected}")
    print("PASS: TC1797 wide MUL and two bounded state-3 fragments (not full ECU execution)")


if __name__ == "__main__":
    main()
