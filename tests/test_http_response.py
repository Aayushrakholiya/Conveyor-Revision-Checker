"""Exercise the real handler over in-memory streams when loopback is restricted."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from service.inventory import InventoryHandler, seed


class RequestStream:
    def __init__(self):
        self.output = bytearray()

    def makefile(self, mode, buffering):
        return io.BytesIO(b"GET /inventory HTTP/1.0\r\nHost: localhost\r\n\r\n")

    def sendall(self, data):
        self.output.extend(data)


class ResponseTests(unittest.TestCase):
    def test_handler_snapshots_and_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder)/"inventory.sqlite"
            for scenario, expected in ((None,503),("initial",200),("received",200)):
                if scenario:
                    seed(scenario,db)
                stream = RequestStream()
                InventoryHandler(stream,("127.0.0.1",1234), SimpleNamespace(db=db))
                header, body = bytes(stream.output).split(b"\r\n\r\n",1)
                self.assertIn(str(expected).encode(),header.splitlines()[0])
                if expected == 200:
                    snapshot = json.loads(body)
                    self.assertTrue(snapshot["complete"])
                    bracket = next(r for r in snapshot["rows"] if (r["part"],r["rev"])==("BRK-400","C"))
                    self.assertEqual(bracket["available"],4 if scenario=="received" else 0)
