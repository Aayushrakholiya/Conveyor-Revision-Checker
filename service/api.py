# FILE : api.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Expose the SQLite inventory snapshot through the optional FastAPI server.

import sqlite3
from fastapi import FastAPI, HTTPException
from .inventory import snapshot

app = FastAPI(title="Conveyor inventory")


# ---------------------------------------------------------
# FUNCTION : inventory
# DESCRIPTION :
# Return the stock snapshot or raise HTTP 503 on a SQLite failure.
# PARAMETERS : None
# RETURNS : The complete inventory snapshot dictionary.
# ---------------------------------------------------------
@app.get("/inventory")
def inventory():
    try:
        return snapshot()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Inventory unavailable") from exc
