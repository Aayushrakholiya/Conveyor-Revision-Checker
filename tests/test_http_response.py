# FILE : test_http_response.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Exercise inventory HTTP responses through in-memory request and response streams.

"""Exercise the real handler over in-memory streams when loopback is restricted."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from service.inventory import InventoryHandler, seed


# -------------------------------------------------------------
# CLASS : RequestStream
# PURPOSE : Emulate the socket methods needed by the handler and retain all response bytes.
# -------------------------------------------------------------
class RequestStream:
    # ---------------------------------------------------------
    # FUNCTION : __init__
    # DESCRIPTION :
    # Initialize a byte buffer for captured HTTP response output.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None.
    # ---------------------------------------------------------
    def __init__(self):
        self.output = bytearray()

    # ---------------------------------------------------------
    # FUNCTION : makefile
    # DESCRIPTION :
    # Provide a fixed inventory GET request as a readable binary stream.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # mode - Requested file mode; unused by the fixed request fixture.
    # buffering - Requested buffer size; unused by the in-memory fixture.
    # RETURNS : A fresh BytesIO stream containing an HTTP/1.0 request.
    # ---------------------------------------------------------
    def makefile(self, mode, buffering):
        return io.BytesIO(b"GET /inventory HTTP/1.0\r\nHost: localhost\r\n\r\n")

    # ---------------------------------------------------------
    # FUNCTION : sendall
    # DESCRIPTION :
    # Append handler output to the captured response buffer.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # data - Response bytes written by the HTTP handler.
    # RETURNS : None.
    # ---------------------------------------------------------
    def sendall(self, data):
        self.output.extend(data)


# -------------------------------------------------------------
# CLASS : ResponseTests
# PURPOSE : Verify handler status codes and stock payloads without requiring a loopback socket.
# -------------------------------------------------------------
class ResponseTests(unittest.TestCase):
    # ---------------------------------------------------------
    # FUNCTION : test_handler_snapshots_and_failure
    # DESCRIPTION :
    # Verify missing-stock-table failures and seeded snapshots through in-memory HTTP streams.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_handler_snapshots_and_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "inventory.sqlite"
            for scenario, expected in (
                (None, 503),
                ("initial", 200),
                ("received", 200),
            ):
                if scenario:
                    seed(scenario, db)
                stream = RequestStream()
                InventoryHandler(stream, ("127.0.0.1", 1234), SimpleNamespace(db=db))
                header, body = bytes(stream.output).split(b"\r\n\r\n", 1)
                self.assertIn(str(expected).encode(), header.splitlines()[0])
                if expected == 200:
                    snapshot = json.loads(body)
                    self.assertTrue(snapshot["complete"])
                    bracket = next(
                        r
                        for r in snapshot["rows"]
                        if (r["part"], r["rev"]) == ("BRK-400", "C")
                    )
                    self.assertEqual(
                        bracket["available"], 4 if scenario == "received" else 0
                    )
