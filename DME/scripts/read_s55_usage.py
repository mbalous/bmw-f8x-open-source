#!/usr/bin/env python3
"""Read the S55 DME's RPM/torque usage histogram over BMW ENET."""

import argparse
import socket
import struct
import sys

from active_sound.s55_did5ffd import (
    HSFZ_PORT,
    HsfzProtocolError,
    UdsNegativeResponse,
    discover_gateway_ip,
    hsfz_uds_request,
)


RPM_BINS = 8
TORQUE_BINS = 6
COUNTERS = struct.Struct(f">{RPM_BINS * TORQUE_BINS}I")
REPLY_HEADER = bytes.fromhex("62 40 80")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", help="ENET gateway IP; omit to use discovery")
    parser.add_argument("--timeout", type=float, default=5.0, help="Socket timeout in seconds")
    parser.add_argument("--percent", action="store_true", help="Show share of samples per bin")
    args = parser.parse_args()

    try:
        gateway_ip = args.ip or discover_gateway_ip(timeout=min(args.timeout, 2.0))
        with socket.create_connection((gateway_ip, HSFZ_PORT), args.timeout) as sock:
            reply = hsfz_uds_request(sock, bytes.fromhex("22 40 80"))
        if len(reply) != len(REPLY_HEADER) + COUNTERS.size or not reply.startswith(REPLY_HEADER):
            raise HsfzProtocolError(f"Unexpected 0x4080 reply: {reply.hex(' ').upper()}")
    except (OSError, HsfzProtocolError, UdsNegativeResponse) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    counts = COUNTERS.unpack_from(reply, len(REPLY_HEADER))
    total = sum(counts)
    print(f"DME 0x12 DID 0x4080 | total recorded samples: {total:,}")
    if total == 0:
        print("All counters are zero; there is no recorded distribution.")
        return 0

    print("\nTorque and RPM bins run from low to high. Bin boundaries depend on calibration.")
    headings = [f"RPM {index}" for index in range(RPM_BINS)]
    print("Torque bin" + "".join(f"{heading:>12}" for heading in headings))
    for torque_bin in range(TORQUE_BINS):
        start = torque_bin * RPM_BINS
        row = counts[start : start + RPM_BINS]
        cells = [f"{count / total:.2%}" if args.percent else str(count) for count in row]
        print(f"{torque_bin:>10}" + "".join(f"{cell:>12}" for cell in cells))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
