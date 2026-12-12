import copy
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen
from http.server import ThreadingHTTPServer

from check import EXT, load_inputs, reconcile
from service.inventory import InventoryHandler, seed, snapshot
from tools.make_scene import generate


class ConveyorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name)/"test.sqlite"
        self.release, self.scene = load_inputs()

    def result(self, scenario):
        seed(scenario, self.db)
        return reconcile(self.release, self.scene, snapshot(self.db))

    def test_receipts(self):
        for state, shortage in (("initial",4),("partial",2),("received",0),("received",0)):
            result = self.result(state)
            bracket = result["lines"][-1]
            self.assertEqual((bracket["shortage"], bracket["other"], len(bracket["paths"])), (shortage,{"B":4},4))
            self.assertEqual(result["ready"], shortage == 0)

    def test_assets_match_generator(self):
        usd, manifest = generate()
        self.assertEqual(usd, (EXT/"data/conveyor.usda").read_text())
        self.assertEqual(manifest, self.scene)
        self.assertEqual(len(manifest["occurrences"]), 8)
        self.assertEqual(usd.count("custom string checker:part"), 8)

    def test_unknown_is_distinct_from_zero(self):
        lines = reconcile(self.release, self.scene)["lines"]
        self.assertTrue(all(x["shortage"] is None and not x["ready"] for x in lines))
        seed("received", self.db)
        snap = snapshot(self.db)
        snap["rows"] = []
        self.assertEqual(reconcile(self.release,self.scene,snap)["lines"][-1]["shortage"],4)

    def test_model_issues(self):
        self.scene["occurrences"].pop()
        self.scene["occurrences"][-1]["rev"] = "B"
        self.scene["release"] = "R0"
        result = self.result("received")
        self.assertFalse(result["ready"])
        self.assertTrue(result["errors"])
        self.assertEqual(len(result["lines"][-1]["issues"]),2)

    def test_unexpected_prim(self):
        self.scene["occurrences"].append(dict(part="NEW",rev="A",path="/Conveyor/New"))
        result = self.result("received")
        self.assertFalse(result["ready"])
        self.assertIn("/Conveyor/New",result["errors"][0])

    def test_malformed_snapshot(self):
        seed("initial",self.db)
        for change in (dict(complete=False),dict(rows=None),dict(as_of="today")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reconcile(self.release,self.scene,snapshot(self.db) | change)
        snap = snapshot(self.db)
        snap["rows"].append(copy.copy(snap["rows"][0]))
        with self.assertRaises(ValueError):
            reconcile(self.release,self.scene,snap)

    def test_invalid_demand(self):
        self.release["rows"][0]["required"] = True
        with self.assertRaises(ValueError):
            self.result("received")

    def test_http_contract(self):
        seed("partial",self.db)
        with ThreadingHTTPServer(("127.0.0.1",0), InventoryHandler) as server:
            server.db = self.db
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with urlopen(f"http://127.0.0.1:{server.server_port}/inventory", timeout=3) as res:
                    result = reconcile(self.release,self.scene,json.load(res))
                self.assertEqual(result["lines"][-1]["available"],2)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
