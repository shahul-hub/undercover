"""The claims database: its schema and the business data it starts from."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_PATH = ROOT / "backend" / "undercover.db"

# Only these files are ever read, so the answer key cannot reach the database.
RECORDS = ("claims.json", "policies.json", "customers.json")
REFERENCE = ("plans.json", "handlers.json", "company.json")
WORDING = "policy_wording.md"

TABLES = ("claims", "policies", "customers", "reference", "steps")
SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    thread_id TEXT,
    decision TEXT,
    payout_cents INTEGER,
    section TEXT,
    reason TEXT,
    decided_at TEXT,
    paid_cents INTEGER,
    paid_at TEXT,
    signed_off_by TEXT,
    signed_off_at TEXT
);
CREATE TABLE IF NOT EXISTS policies (policy_id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reference (name TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    """Open the database named in UNDERCOVER_DB, or the default one."""
    path = os.getenv("UNDERCOVER_DB") or DEFAULT_PATH
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """Give a request its own connection and commit what it changes."""
    with closing(connect()) as conn, conn:
        yield conn


def _read(name: str) -> str:
    return (DATA / name).read_text(encoding="utf-8")


def _seed(conn: sqlite3.Connection) -> None:
    claims, policies, customers = (json.loads(_read(name)) for name in RECORDS)
    conn.executemany(
        "INSERT INTO claims (claim_id, data) VALUES (?, ?)",
        [(c["claim_id"], json.dumps(c)) for c in claims],
    )
    conn.executemany(
        "INSERT INTO policies VALUES (?, ?)",
        [(p["policy_id"], json.dumps(p)) for p in policies],
    )
    conn.executemany(
        "INSERT INTO customers VALUES (?, ?)",
        [(c["customer_id"], json.dumps(c)) for c in customers],
    )
    reference = [(name.removesuffix(".json"), _read(name)) for name in REFERENCE]
    reference.append(("wording", json.dumps(_read(WORDING))))
    conn.executemany("INSERT INTO reference VALUES (?, ?)", reference)


def init() -> None:
    """Create the tables and fill them from data/ if they are empty."""
    with closing(connect()) as conn, conn:
        conn.executescript(SCHEMA)
        if not conn.execute("SELECT 1 FROM claims LIMIT 1").fetchone():
            _seed(conn)


def reset() -> None:
    """Throw away all work and start the queue over."""
    with closing(connect()) as conn, conn:
        for table in TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    init()


def reference(conn: sqlite3.Connection, name: str) -> Any:
    """Return a reference record: plans, handlers, company or wording."""
    row = conn.execute("SELECT data FROM reference WHERE name = ?", (name,)).fetchone()
    return json.loads(row["data"])
