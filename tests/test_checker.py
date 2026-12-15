# FILE : test_checker.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Verify reconciliation rules, generated assets, and the live HTTP inventory contract.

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


# -------------------------------------------------------------
# CLASS : ConveyorTests
# PURPOSE : Exercise checker rules with fresh inputs and an isolated database for each test.
# -------------------------------------------------------------
class ConveyorTests(unittest.TestCase):
    # ---------------------------------------------------------
    # FUNCTION : setUp
    # DESCRIPTION :
    # Create an isolated temporary database path and load fresh release and scene inputs.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; registers temporary-directory cleanup with unittest.
    # ---------------------------------------------------------
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "test.sqlite"
        self.release, self.scene = load_inputs()

    # ---------------------------------------------------------
    # FUNCTION : result
    # DESCRIPTION :
    # Seed the requested stock scenario and reconcile it against the test inputs.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # scenario - Inventory scenario name to seed in the temporary database.
    # RETURNS : The reconciliation result for the selected scenario.
    # ---------------------------------------------------------
    def result(self, scenario):
        seed(scenario, self.db)
        return reconcile(self.release, self.scene, snapshot(self.db))

    # ---------------------------------------------------------
    # FUNCTION : test_receipts
    # DESCRIPTION :
    # Verify successive receipts reduce exact-revision shortages and preserve other stock.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_receipts(self):
        for state, shortage in (
            ("initial", 4),
            ("partial", 2),
            ("received", 0),
            ("received", 0),
        ):
            result = self.result(state)
            bracket = result["lines"][-1]
            self.assertEqual(
                (bracket["shortage"], bracket["other"], len(bracket["paths"])),
                (shortage, {"B": 4}, 4),
            )
            self.assertEqual(result["ready"], shortage == 0)

    # ---------------------------------------------------------
    # FUNCTION : test_assets_match_generator
    # DESCRIPTION :
    # Verify checked-in scene assets match the generator and contain eight occurrences.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_assets_match_generator(self):
        usd, manifest = generate()
        self.assertEqual(usd, (EXT / "data/conveyor.usda").read_text())
        self.assertEqual(manifest, self.scene)
        self.assertEqual(len(manifest["occurrences"]), 8)
        self.assertEqual(usd.count("custom string checker:part"), 8)

    # ---------------------------------------------------------
    # FUNCTION : test_unknown_is_distinct_from_zero
    # DESCRIPTION :
    # Verify unavailable inventory stays unknown while an empty complete snapshot implies zero.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_unknown_is_distinct_from_zero(self):
        lines = reconcile(self.release, self.scene)["lines"]
        self.assertTrue(all(x["shortage"] is None and not x["ready"] for x in lines))
        seed("received", self.db)
        snap = snapshot(self.db)
        snap["rows"] = []
        self.assertEqual(
            reconcile(self.release, self.scene, snap)["lines"][-1]["shortage"], 4
        )

    # ---------------------------------------------------------
    # FUNCTION : test_model_issues
    # DESCRIPTION :
    # Verify missing positions, wrong revisions, and release mismatches prevent readiness.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_model_issues(self):
        self.scene["occurrences"].pop()
        self.scene["occurrences"][-1]["rev"] = "B"
        self.scene["release"] = "R0"
        result = self.result("received")
        self.assertFalse(result["ready"])
        self.assertTrue(result["errors"])
        self.assertEqual(len(result["lines"][-1]["issues"]), 2)

    # ---------------------------------------------------------
    # FUNCTION : test_unexpected_prim
    # DESCRIPTION :
    # Verify an unreleased component is reported with its model path.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_unexpected_prim(self):
        self.scene["occurrences"].append(
            dict(part="NEW", rev="A", path="/Conveyor/New")
        )
        result = self.result("received")
        self.assertFalse(result["ready"])
        self.assertIn("/Conveyor/New", result["errors"][0])

    # ---------------------------------------------------------
    # FUNCTION : test_malformed_snapshot
    # DESCRIPTION :
    # Verify incomplete headers, invalid timestamps, and duplicate stock keys are rejected.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_malformed_snapshot(self):
        seed("initial", self.db)
        for change in (dict(complete=False), dict(rows=None), dict(as_of="today")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reconcile(self.release, self.scene, snapshot(self.db) | change)
        snap = snapshot(self.db)
        snap["rows"].append(copy.copy(snap["rows"][0]))
        with self.assertRaises(ValueError):
            reconcile(self.release, self.scene, snap)

    # ---------------------------------------------------------
    # FUNCTION : test_invalid_demand
    # DESCRIPTION :
    # Verify a boolean cannot be accepted as a required integer quantity.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_invalid_demand(self):
        self.release["rows"][0]["required"] = True
        with self.assertRaises(ValueError):
            self.result("received")

    # ---------------------------------------------------------
    # FUNCTION : test_http_contract
    # DESCRIPTION :
    # Verify a real local HTTP response reconciles the partial-receipt scenario.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; assertion failures fail the test.
    # ---------------------------------------------------------
    def test_http_contract(self):
        seed("partial", self.db)
        with ThreadingHTTPServer(("127.0.0.1", 0), InventoryHandler) as server:
            server.db = self.db
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(
                    f"http://127.0.0.1:{server.server_port}/inventory", timeout=3
                ) as res:
                    result = reconcile(self.release, self.scene, json.load(res))
                self.assertEqual(result["lines"][-1]["available"], 2)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
