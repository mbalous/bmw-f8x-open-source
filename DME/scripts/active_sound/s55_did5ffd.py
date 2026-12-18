#!/usr/bin/env python3
"""Read, enable, or disable BMW S55 DME DID 0x5FFD over ENET/HSFZ.

DID 0x5FFD is a stock Bosch MEVD17.2.G persistent NVRAM flag on DME 0x12:
  - 0x00: enabled  (inhibit cleared; overrun sound/burble allowed per CW_SOUND)
  - 0x01: disabled (inhibit set; overrun sound/burble blocked when CW_SOUND bit 4 is set)

See research/active_sound/S55_BM3_ASD_DID_5FFD_research.md for protocol and
firmware details.
"""

from __future__ import annotations

import argparse
import socket
import struct
import sys

HSFZ_PORT = 6801
ZGW_DISCOVERY_PORT = 6811
HSFZ_CTRL_DATA = 0x0001
HSFZ_CTRL_ACK = 0x0002
HSFZ_CTRL_ERR_TESTER_ADDR = 0x0040

TESTER_ADDR = 0xF4
DEFAULT_TESTER_ADDRS = (0xF4, 0xF5)
DME_ADDR = 0x12
DID_5FFD = 0x5FFD

NRC_NAMES: dict[int, str] = {
    0x10: "generalReject",
    0x11: "serviceNotSupported",
    0x12: "subFunctionNotSupported",
    0x13: "incorrectMessageLengthOrInvalidFormat",
    0x22: "conditionsNotCorrect",
    0x31: "requestOutOfRange",
    0x33: "securityAccessDenied",
    0x72: "generalProgrammingFailure",
    0x78: "requestCorrectlyReceived-ResponsePending",
    0x7E: "subFunctionNotSupportedInActiveSession",
    0x7F: "serviceNotSupportedInActiveSession",
}


class HsfzProtocolError(RuntimeError):
    """Raised on malformed or truncated HSFZ/UDS traffic."""


class HsfzTesterAddressInUse(HsfzProtocolError):
    """Raised when the gateway rejects the tester address with HSFZ control 0x0040."""

    def __init__(self, tester_addr: int) -> None:
        self.tester_addr = tester_addr
        super().__init__(
            f"Gateway rejected tester address 0x{tester_addr:02X} (HSFZ 0x0040: already in use)"
        )


class UdsNegativeResponse(RuntimeError):
    """Raised when the ECU returns a UDS Negative Response (0x7F)."""

    def __init__(self, sid: int, nrc: int) -> None:
        self.sid = sid
        self.nrc = nrc
        name = NRC_NAMES.get(nrc, "unknown")
        super().__init__(f"UDS negative response for SID 0x{sid:02X}: NRC 0x{nrc:02X} ({name})")


def hsfz_pack(ctrl: int, payload: bytes) -> bytes:
    return struct.pack("!IH", len(payload), ctrl) + payload


def recv_exact(sock: socket.socket, count: int) -> bytes:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            raise HsfzProtocolError(
                f"Connection closed while reading {count} bytes (got {len(buf)})"
            )
        buf.extend(chunk)
    return bytes(buf)


def hsfz_recv_frame(sock: socket.socket, *, max_payload: int | None = None) -> tuple[int, bytes]:
    header = recv_exact(sock, 6)
    length, ctrl = struct.unpack("!IH", header)
    if max_payload is not None and length > max_payload:
        raise HsfzProtocolError(f"HSFZ payload length {length} exceeds {max_payload} bytes")
    payload = recv_exact(sock, length) if length else b""
    return ctrl, payload


def discover_gateway_ip(timeout: float = 2.0, broadcast: str = "255.255.255.255") -> str:
    """Discover BMW ZGW/FEM ENET gateway IP via UDP port 6811."""
    probe = struct.pack("!IH", 0, 0x0011)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp.settimeout(timeout)
        udp.sendto(probe, (broadcast, ZGW_DISCOVERY_PORT))
        try:
            _data, addr = udp.recvfrom(1024)
        except TimeoutError as exc:
            raise TimeoutError(
                "No ENET gateway replied to UDP 6811 discovery; pass --ip <gateway_ip> explicitly."
            ) from exc
        return addr[0]


def hsfz_uds_request(
    sock: socket.socket,
    uds_request: bytes,
    *,
    dst: int = DME_ADDR,
    src: int = TESTER_ADDR,
) -> bytes:
    """Send a UDS request over HSFZ and return the final UDS response bytes."""
    if not uds_request:
        raise ValueError("uds_request must be non-empty")
    req_sid = uds_request[0]
    sock.sendall(hsfz_pack(HSFZ_CTRL_DATA, bytes([src, dst]) + uds_request))

    while True:
        ctrl, payload = hsfz_recv_frame(sock)
        if ctrl == HSFZ_CTRL_ACK:
            continue
        if ctrl == HSFZ_CTRL_ERR_TESTER_ADDR:
            raise HsfzTesterAddressInUse(src)
        if ctrl != HSFZ_CTRL_DATA or len(payload) < 3:
            continue
        resp_src, resp_dst = payload[0], payload[1]
        if resp_src != dst or resp_dst != src:
            continue
        uds = payload[2:]
        if len(uds) == 3 and uds[0] == 0x7F and uds[1] == req_sid and uds[2] == 0x78:
            continue
        if len(uds) >= 3 and uds[0] == 0x7F and uds[1] == req_sid:
            raise UdsNegativeResponse(req_sid, uds[2])
        return uds


def read_did_5ffd(sock: socket.socket, *, src: int = TESTER_ADDR) -> int:
    """Read DID 0x5FFD (22 5F FD) from DME 0x12 and return 0 or 1."""
    req = struct.pack("!BH", 0x22, DID_5FFD)
    resp = hsfz_uds_request(sock, req, src=src)
    expected_prefix = struct.pack("!BH", 0x62, DID_5FFD)
    if len(resp) != 4 or not resp.startswith(expected_prefix):
        raise HsfzProtocolError(f"Unexpected 0x22 5F FD response: {resp.hex()}")
    return resp[3]


def write_did_5ffd(sock: socket.socket, value: int, *, src: int = TESTER_ADDR) -> None:
    """Write DID 0x5FFD (2E 5F FD <value>) to DME 0x12 (0=enable, 1=disable)."""
    if value not in (0, 1):
        raise ValueError(f"DID 0x5FFD value must be 0 or 1, got {value}")
    req = struct.pack("!BHB", 0x2E, DID_5FFD, value)
    resp = hsfz_uds_request(sock, req, src=src)
    expected = struct.pack("!BH", 0x6E, DID_5FFD)
    if resp != expected:
        raise HsfzProtocolError(f"Unexpected 0x2E 5F FD response: {resp.hex()}")


def format_state(value: int) -> str:
    if value == 0:
        return "0x00 (ENABLED - inhibit cleared)"
    if value == 1:
        return "0x01 (DISABLED - inhibit set)"
    return f"0x{value:02X} (unexpected)"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read, enable, or disable BMW S55 DME DID 0x5FFD over ENET/HSFZ."
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--read",
        action="store_true",
        help="Read current DID 0x5FFD state from DME 0x12 (UDS 22 5F FD).",
    )
    action.add_argument(
        "--enable",
        action="store_true",
        help="Write 0x00 to DID 0x5FFD (UDS 2E 5F FD 00) and verify via read-back.",
    )
    action.add_argument(
        "--disable",
        action="store_true",
        help="Write 0x01 to DID 0x5FFD (UDS 2E 5F FD 01) and verify via read-back.",
    )
    parser.add_argument(
        "--ip",
        help="Vehicle ENET gateway IP (e.g. 169.254.64.104). Omit to use UDP 6811 discovery.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=HSFZ_PORT,
        help=f"HSFZ TCP port (default: {HSFZ_PORT}).",
    )
    parser.add_argument(
        "--tester",
        type=lambda s: int(s, 0),
        help="HSFZ tester address (e.g. 0xF4 or 0xF5). Omit to try 0xF4 then fall back to 0xF5.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Socket timeout in seconds (default: 5.0).",
    )
    return parser.parse_args(argv)


def _run_action(
    gateway_ip: str, port: int, timeout: float, args: argparse.Namespace, tester_addr: int
) -> int:
    with socket.create_connection((gateway_ip, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        if args.read:
            val = read_did_5ffd(sock, src=tester_addr)
            print(f"DME 0x12 DID 0x5FFD (tester 0x{tester_addr:02X}): {format_state(val)}")
            return 0

        target = 0 if args.enable else 1
        write_did_5ffd(sock, target, src=tester_addr)
        actual = read_did_5ffd(sock, src=tester_addr)
        print(
            f"DME 0x12 DID 0x5FFD written (tester 0x{tester_addr:02X}) -> {format_state(actual)}"
        )
        if actual != target:
            print(
                f"ERROR: read-back mismatch (expected 0x{target:02X}, got 0x{actual:02X})",
                file=sys.stderr,
            )
            return 2
        return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    tester_addrs = (args.tester,) if args.tester is not None else DEFAULT_TESTER_ADDRS
    try:
        gateway_ip = args.ip or discover_gateway_ip(timeout=min(args.timeout, 2.0))
        last_exc: Exception | None = None
        for tester_addr in tester_addrs:
            try:
                return _run_action(gateway_ip, args.port, args.timeout, args, tester_addr)
            except HsfzTesterAddressInUse as exc:
                last_exc = exc
        assert last_exc is not None
        raise last_exc
    except (OSError, HsfzProtocolError, UdsNegativeResponse) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
