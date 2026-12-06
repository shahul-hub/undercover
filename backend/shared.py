"""What the backend's route modules share: the database, the clock and claim lookups."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from backend.database import connect
from backend.models import Claim, Decision, Payment, SectionRef


def database() -> Iterator[sqlite3.Connection]:
    """Open the database for one request and commit if the request succeeds."""
    with closing(connect()) as connection, connection:
        yield connection


Database = Annotated[sqlite3.Connection, Depends(database)]


def now() -> str:
    """Return the current time in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def find_claim(db: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return one claim's row, or raise a 404."""
    row = db.execute(
        "SELECT * FROM claim_view WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Claim {claim_id} not found")
    return row


def sections_read(db: sqlite3.Connection, claim_id: str) -> list[SectionRef]:
    """List the sections of the documents the agent has read on a claim."""
    rows = db.execute(
        "SELECT documents.document, documents.section, documents.title"
        " FROM reads JOIN documents USING (document, section)"
        " WHERE reads.claim_id = ? ORDER BY reads.read_id",
        (claim_id,),
    ).fetchall()
    return [SectionRef(**dict(row)) for row in rows]


def to_claim(db: sqlite3.Connection, row: sqlite3.Row) -> Claim:
    """Build a claim in full, with its decision, payment and reading, from its row."""
    decision = None
    if row["decision"] is not None:
        decision = Decision(**{field: row[field] for field in Decision.model_fields})
    payment = None
    if row["paid_at"] is not None:
        payment = Payment(**{field: row[field] for field in Payment.model_fields})
    return Claim(
        **json.loads(row["record"])
        | {
            "status": row["status"],
            "customer_name": row["customer_name"],
            "thread_id": row["thread_id"],
            "attempts": row["attempts"],
            "decision": decision,
            "payment": payment,
            "sections_read": sections_read(db, row["claim_id"]),
        }
    )
