#!/usr/bin/env python3
"""Serve read-only DME identity over loopback HSFZ from a QEMU PFlash snapshot."""

import argparse
import socketserver
import subprocess

from scripts.active_sound.s55_did5ffd import (
    DME_ADDR,
    HSFZ_CTRL_ACK,
    HSFZ_CTRL_DATA,
    HSFZ_PORT,
    HsfzProtocolError,
    hsfz_pack,
    hsfz_recv_frame,
)

from .check_startup import (
    ENTRY,
    FLASH_BASE,
    IMAGE,
    PC,
    REFERENCE,
    GdbStub,
    debugger_command,
    qemu_command,
    read_pinned_images,
)


SOFTWARE_RECORDS = (
    (0x06, 0x3FFD8F),  # BTLD
    (0x08, 0x3FFD01),  # Program SWFL
    (0x08, 0x1FFD01),  # Calibration SWFL
)
TEST_VIN = b"TESTS55EMU0000001"


def read_identity(qemu):
    image, _ = read_pinned_images(IMAGE, REFERENCE)
    command = debugger_command(qemu_command(qemu, IMAGE, REFERENCE))
    records = bytearray()
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as process:
        try:
            gdb = GdbStub(process, timeout=10)
            gdb.exchange("?")
            if gdb.registers()[PC] != ENTRY:
                raise RuntimeError(f"Expected initial PC {ENTRY:#010x}")
            for record_type, offset in SOFTWARE_RECORDS:
                identifier = gdb.memory(FLASH_BASE + offset, 7)
                if identifier != image[offset:offset + 7]:
                    raise RuntimeError(f"Software identifier mismatch at {FLASH_BASE + offset:#010x}")
                records.append(record_type)
                records.extend(identifier)
        finally:
            if process.poll() is None:
                process.kill()

    # One application inventory, a two-byte record count and an empty fingerprint.
    inventory = b"\x01\x01" + len(SOFTWARE_RECORDS).to_bytes(2, "big") + bytes(13) + records
    return {b"\xf1\x01": inventory, b"\xf1\x90": TEST_VIN}


def identity_response(request, values):
    sid = request[0]
    if sid != 0x22:
        return bytes((0x7F, sid, 0x11))
    if len(request) < 3 or len(request) % 2 == 0:
        return b"\x7f\x22\x13"
    response = bytearray(b"\x62")
    for offset in range(1, len(request), 2):
        did = request[offset:offset + 2]
        if did not in values:
            return b"\x7f\x22\x31"
        response.extend(did + values[did])
    return bytes(response)


class IdentityHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            while True:
                control, payload = hsfz_recv_frame(self.request, max_payload=4096)
                if control != HSFZ_CTRL_DATA or len(payload) < 3:
                    continue
                tester, target = payload[:2]
                if target != DME_ADDR:
                    continue
                response = identity_response(payload[2:], self.server.values)
                self.request.sendall(
                    hsfz_pack(HSFZ_CTRL_ACK, payload) +
                    hsfz_pack(HSFZ_CTRL_DATA, bytes((target, tester)) + response)
                )
        except (HsfzProtocolError, OSError):
            # A disconnect, timeout or malformed frame ends only this connection.
            return


class IdentityServer(socketserver.TCPServer):
    allow_reuse_address = True

    def __init__(self, port, values):
        self.values = values
        super().__init__(("127.0.0.1", port), IdentityHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", required=True, help="QEMU binary built by build_qemu.sh")
    parser.add_argument("--port", type=int, default=HSFZ_PORT, help="loopback TCP port (0 selects a free port)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    try:
        with IdentityServer(args.port, read_identity(args.qemu)) as server:
            host, port = server.server_address
            print(f"Read-only S55 DME 0x12 HSFZ identity listening on {host}:{port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Identity server failed: {error}\n")


if __name__ == "__main__":
    main()
