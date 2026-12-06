"""Runs of the queue agent, and putting a claim the agent failed on back right."""

import json
import sqlite3
import uuid

from fastapi import APIRouter, HTTPException

from backend.models import (
    Claim,
    FailRequest,
    FinishRequest,
    Run,
    StartRunRequest,
    TodosRequest,
)
from backend.shared import Database, find_claim, now, to_claim

router = APIRouter()

MAX_ATTEMPTS = 2


def to_run(row: sqlite3.Row) -> Run:
    """Build a run from its row."""
    return Run(
        run_id=row["run_id"],
        cap=row["cap"],
        state=row["state"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        todos=json.loads(row["todos"]),
        summary=row["summary"],
    )


def find_run(db: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    """Return one run's row, or raise a 404."""
    row = db.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"Run {run_id} not found")
    return row


@router.post("/api/runs", operation_id="start_run")
def start_run(request: StartRunRequest, db: Database) -> Run:
    """Start a run of the queue agent, with a cap on its claims or 0 for none."""
    run_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO runs VALUES (?, ?, 'running', ?, NULL, '[]', NULL)",
        (run_id, request.cap, now()),
    )
    return to_run(find_run(db, run_id))


@router.get("/api/runs/latest", operation_id="get_latest_run")
def get_latest_run(db: Database) -> Run:
    """Get the most recent run of the queue agent."""
    row = db.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
    if row is None:
        raise HTTPException(404, "There has been no run yet")
    return to_run(row)


@router.put("/api/runs/{run_id}/todos", operation_id="update_todos")
def update_todos(run_id: str, request: TodosRequest, db: Database) -> Run:
    """Replace the run's whole to-do list."""
    find_run(db, run_id)
    db.execute(
        "UPDATE runs SET todos = ? WHERE run_id = ?",
        (json.dumps([item.model_dump() for item in request.items]), run_id),
    )
    return to_run(find_run(db, run_id))


@router.post("/api/runs/{run_id}/finish", operation_id="finish_run")
def finish_run(run_id: str, request: FinishRequest, db: Database) -> Run:
    """Finish a run with a short summary for the handlers."""
    if find_run(db, run_id)["state"] != "running":
        raise HTTPException(409, f"Run {run_id} has already finished")
    db.execute(
        "UPDATE runs SET state = 'finished', finished_at = ?, summary = ?"
        " WHERE run_id = ?",
        (now(), request.summary, run_id),
    )
    return to_run(find_run(db, run_id))


@router.post("/api/claims/{claim_id}/fail", operation_id="fail_claim")
def fail_claim(claim_id: str, request: FailRequest, db: Database) -> Claim:
    """Requeue a failed claim, or leave it for a handler after two failures."""
    claim = find_claim(db, claim_id)
    if claim["status"] != "in_progress":
        raise HTTPException(409, f"Claim {claim_id} is not in progress")
    attempts = claim["attempts"] + 1
    status = "waiting" if attempts < MAX_ATTEMPTS else "needs_handler"
    db.execute(
        "UPDATE claims SET status = ?, attempts = ? WHERE claim_id = ?",
        (status, attempts, claim_id),
    )
    db.execute(
        "INSERT INTO steps (claim_id, thread_id, kind, content, created_at)"
        " VALUES (?, ?, 'problem', ?, ?)",
        (claim_id, claim["thread_id"], request.reason, now()),
    )
    return to_claim(db, find_claim(db, claim_id))
