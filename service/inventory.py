# FILE : inventory.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Seed repeatable inventory scenarios and serve complete SQLite stock snapshots.

"""Transactional inventory fixtures and a complete read-only HTTP snapshot."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "inventory.sqlite"
SCENARIOS = {"initial": 0, "partial": 2, "received": 4}


# ---------------------------------------------------------
# FUNCTION : seed
# DESCRIPTION :
# Replace all stock rows with a repeatable receipt scenario in one transaction.
# PARAMETERS :
# scenario - Scenario name: initial, partial, or received.
# db - SQLite database path; defaults to the repository inventory.sqlite.
# RETURNS : None.
# ---------------------------------------------------------
def seed(scenario, db=DB):
    rows = [
        ("BASE-100", "A", 1),
        ("MTR-200", "B", 1),
        ("SNS-300", "A", 2),
        ("BRK-400", "B", 4),
        ("BRK-400", "C", SCENARIOS[scenario]),
    ]
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS stock(part TEXT, rev TEXT, available INTEGER, PRIMARY KEY(part,rev))"
        )
        # Replace the scenario atomically so readers cannot observe a partially seeded stockroom.
        conn.execute("DELETE FROM stock")
        conn.executemany("INSERT INTO stock VALUES (?,?,?)", rows)


# ---------------------------------------------------------
# FUNCTION : snapshot
# DESCRIPTION :
# Read all stock rows and attach a timezone-aware UTC timestamp.
# PARAMETERS :
# db - SQLite database path; defaults to the repository inventory.sqlite.
# RETURNS : A complete snapshot with as_of and rows fields.
# ---------------------------------------------------------
def snapshot(db=DB):
    with closing(sqlite3.connect(db)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [
            dict(row) for row in conn.execute("SELECT * FROM stock ORDER BY part, rev")
        ]
    return dict(complete=True, as_of=datetime.now(timezone.utc).isoformat(), rows=rows)


# -------------------------------------------------------------
# CLASS : InventoryHandler
# PURPOSE : Serve read-only inventory snapshots using the database attached to the HTTP server.
# -------------------------------------------------------------
class InventoryHandler(BaseHTTPRequestHandler):
    # ---------------------------------------------------------
    # FUNCTION : do_GET
    # DESCRIPTION :
    # Serve /inventory as JSON, returning 404 for other paths or 503 on database failure.
    # PARAMETERS :
    # self - Instance whose state this method reads or updates.
    # RETURNS : None; writes the HTTP response to the client.
    # ---------------------------------------------------------
    def do_GET(self):
        if self.path != "/inventory":
            self.send_error(404)
            return
        try:
            body = json.dumps(snapshot(self.server.db)).encode()
        except sqlite3.Error:
            self.send_error(503, "Inventory unavailable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=[*SCENARIOS, "serve"])
    action = parser.parse_args().action
    if action == "serve":
        if not DB.exists():
            seed("initial")
        with ThreadingHTTPServer(("127.0.0.1", 8765), InventoryHandler) as server:
            server.db = DB
            print("Inventory on http://127.0.0.1:8765/inventory", flush=True)
            server.serve_forever()
    else:
        seed(action)
        print("Applied", action)
