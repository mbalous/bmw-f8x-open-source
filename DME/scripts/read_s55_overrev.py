#!/usr/bin/env python3
"""Read the S55 DME's overspeed record (UDS DID 0x5FF6) over BMW ENET."""

import argparse
import socket
import sys

from active_sound.s55_did5ffd import (
    HSFZ_PORT,
    HsfzProtocolError,
    UdsNegativeResponse,
    discover_gateway_ip,
    hsfz_uds_request,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", help="ENET gateway IP; omit to use discovery")
    parser.add_argument("--timeout", type=float, default=5.0, help="Socket timeout in seconds")
    args = parser.parse_args()

    try:
        gateway_ip = args.ip or discover_gateway_ip(timeout=min(args.timeout, 2.0))
        with socket.create_connection((gateway_ip, HSFZ_PORT), args.timeout) as sock:
            reply = hsfz_uds_request(sock, bytes.fromhex("22 5F F6"))
        if len(reply) != 22 or not reply.startswith(bytes.fromhex("62 5F F6")):
            raise HsfzProtocolError(f"Unexpected 0x5FF6 reply: {reply.hex(' ').upper()}")
    except (OSError, HsfzProtocolError, UdsNegativeResponse) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    peak = int.from_bytes(reply[3:5], "big")
    odometer = int.from_bytes(reply[10:12], "big")
    print(f"UDS reply: {reply.hex(' ').upper()}")
    print(f"Peak speed: {peak * 0.15625:g} rpm (PVER scale; raw 0x{peak:04X})")
    print(f"Overspeed threshold crossings: {reply[9]}")
    print(f"Overspeed odometer field: {odometer} (raw 0x{odometer:04X})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
