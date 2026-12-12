import sqlite3
from fastapi import FastAPI, HTTPException
from .inventory import snapshot

app = FastAPI(title="Conveyor inventory")


@app.get("/inventory")
def inventory():
    try:
        return snapshot()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Inventory unavailable") from exc
