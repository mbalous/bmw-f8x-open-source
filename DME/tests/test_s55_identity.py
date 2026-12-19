import socket
import threading
import unittest

from emulation.serve_s55_identity import IdentityServer, TEST_VIN
from scripts.active_sound.s55_did5ffd import (
    HSFZ_CTRL_ACK,
    HSFZ_CTRL_DATA,
    HsfzProtocolError,
    UdsNegativeResponse,
    hsfz_pack,
    hsfz_recv_frame,
    hsfz_uds_request,
)


class S55IdentityTest(unittest.TestCase):
    def test_reads_and_reconnect_after_rejected_requests(self):
        inventory = b"\x01\x01\x00\x01" + bytes(13) + bytes.fromhex("0600001a830a3b02")
        with IdentityServer(0, {b"\xf1\x01": inventory, b"\xf1\x90": TEST_VIN}) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with socket.create_connection(server.server_address, timeout=2) as client:
                    payload = bytes.fromhex("f41222f101")
                    frame = hsfz_pack(HSFZ_CTRL_DATA, payload)
                    client.sendall(frame[:4])
                    client.sendall(frame[4:])
                    self.assertEqual(hsfz_recv_frame(client), (HSFZ_CTRL_ACK, payload))
                    self.assertEqual(hsfz_recv_frame(client), (
                        HSFZ_CTRL_DATA, bytes.fromhex("12f462f101") + inventory,
                    ))
                    with self.assertRaises(UdsNegativeResponse) as unsupported:
                        hsfz_uds_request(client, b"\x2e\xf1\x90" + TEST_VIN)
                    self.assertEqual(unsupported.exception.nrc, 0x11)
                    with self.assertRaises(UdsNegativeResponse) as missing:
                        hsfz_uds_request(client, bytes.fromhex("220205"))
                    self.assertEqual(missing.exception.nrc, 0x31)
                    client.sendall(bytes.fromhex("000010010001"))  # Over-limit length, no body.
                    with self.assertRaises(HsfzProtocolError):
                        hsfz_recv_frame(client)

                with socket.create_connection(server.server_address, timeout=2) as client:
                    response = hsfz_uds_request(client, bytes.fromhex("22f101f190"), src=0xF5)
                    self.assertEqual(response, b"\x62\xf1\x01" + inventory + b"\xf1\x90" + TEST_VIN)
            finally:
                server.shutdown()
                thread.join()
