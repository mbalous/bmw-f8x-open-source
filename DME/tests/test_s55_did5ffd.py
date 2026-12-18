import io
import socket
import struct
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout

from scripts.active_sound import s55_did5ffd as mod


class _MockHsfzServer:
    """Minimal local HSFZ/UDS mock matching bm3_asd_{enable,disable}.pcapng wire bytes."""

    def __init__(
        self,
        initial_val: int = 0,
        *,
        send_pending: bool = False,
        write_nrc: int | None = None,
        busy_testers: set[int] | None = None,
    ):
        self.val = initial_val
        self.send_pending = send_pending
        self.write_nrc = write_nrc
        self.busy_testers = busy_testers or set()
        self.received_frames: list[bytes] = []
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(4)
        self._sock.settimeout(0.2)
        self.port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def __enter__(self) -> "_MockHsfzServer":
        self._thread.start()
        return self

    def __exit__(self, *_exc) -> None:
        self._stop.set()
        self._sock.close()
        self._thread.join(timeout=2)

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with conn:
                conn.settimeout(2.0)
                while True:
                    try:
                        hdr = mod.recv_exact(conn, 6)
                    except (mod.HsfzProtocolError, OSError):
                        break
                    length, ctrl = struct.unpack("!IH", hdr)
                    payload = mod.recv_exact(conn, length) if length else b""
                    self.received_frames.append(hdr + payload)
                    if ctrl != mod.HSFZ_CTRL_DATA or len(payload) < 3:
                        continue
                    src, dst, uds = payload[0], payload[1], payload[2:]
                    if src in self.busy_testers:
                        conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_ERR_TESTER_ADDR, bytes([0xFF, src])))
                        break
                    # Gateway ACK (0x0002) echoes request payload
                    conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_ACK, payload))
                    if uds == bytes.fromhex("225ffd"):
                        resp = bytes([dst, src, 0x62, 0x5F, 0xFD, self.val])
                        conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_DATA, resp))
                    elif len(uds) == 4 and uds[:3] == bytes.fromhex("2e5ffd"):
                        if self.send_pending:
                            conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_DATA, bytes([dst, src, 0x7F, 0x2E, 0x78])))
                        if self.write_nrc is not None:
                            conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_DATA, bytes([dst, src, 0x7F, 0x2E, self.write_nrc])))
                        else:
                            self.val = uds[3]
                            conn.sendall(mod.hsfz_pack(mod.HSFZ_CTRL_DATA, bytes([dst, src, 0x6E, 0x5F, 0xFD])))


class S55Did5ffdTests(unittest.TestCase):
    def test_read_returns_current_state(self) -> None:
        with _MockHsfzServer(initial_val=1) as srv:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = mod.main(["--read", "--ip", "127.0.0.1", "--port", str(srv.port)])
            self.assertEqual(rc, 0)
            self.assertIn("0x01 (DISABLED", out.getvalue())
            self.assertEqual(srv.received_frames, [bytes.fromhex("000000050001f412225ffd")])

    def test_disable_and_enable_match_capture_wire_bytes(self) -> None:
        with _MockHsfzServer(initial_val=0, send_pending=True) as srv:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = mod.main(["--disable", "--ip", "127.0.0.1", "--port", str(srv.port)])
            self.assertEqual(rc, 0)
            self.assertEqual(srv.val, 1)
            self.assertEqual(
                srv.received_frames,
                [
                    bytes.fromhex("000000060001f4122e5ffd01"),
                    bytes.fromhex("000000050001f412225ffd"),
                ],
            )

        with _MockHsfzServer(initial_val=1) as srv:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = mod.main(["--enable", "--ip", "127.0.0.1", "--port", str(srv.port)])
            self.assertEqual(rc, 0)
            self.assertEqual(srv.val, 0)
            self.assertEqual(
                srv.received_frames,
                [
                    bytes.fromhex("000000060001f4122e5ffd00"),
                    bytes.fromhex("000000050001f412225ffd"),
                ],
            )

    def test_negative_response_reports_nrc_and_exits_nonzero(self) -> None:
        with _MockHsfzServer(initial_val=0, write_nrc=0x22) as srv:
            err = io.StringIO()
            with redirect_stderr(err):
                rc = mod.main(["--disable", "--ip", "127.0.0.1", "--port", str(srv.port)])
            self.assertEqual(rc, 1)
            self.assertIn("0x22 (conditionsNotCorrect)", err.getvalue())

    def test_falls_back_to_0xf5_when_0xf4_is_in_use(self) -> None:
        with _MockHsfzServer(initial_val=0, busy_testers={0xF4}) as srv:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = mod.main(["--read", "--ip", "127.0.0.1", "--port", str(srv.port)])
            self.assertEqual(rc, 0)
            self.assertIn("tester 0xF5", out.getvalue())
            self.assertIn("0x00 (ENABLED", out.getvalue())
            self.assertEqual(
                srv.received_frames,
                [
                    bytes.fromhex("000000050001f412225ffd"),
                    bytes.fromhex("000000050001f512225ffd"),
                ],
            )


if __name__ == "__main__":
    unittest.main()
