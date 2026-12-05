"""Working a claim: its state, steps, decision, payment and sign-off."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from backend import db, records
from backend.models import (
    Claim,
    DecisionInput,
    PaymentInput,
    SignOffInput,
    StartInput,
    Step,
    StepInput,
)

router = APIRouter(prefix="/api/claims/{claim_id}")
Db = Annotated[sqlite3.Connection, Depends(db.get_db)]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise HTTPException(409, message)


def _limit_cents(conn: sqlite3.Connection) -> int:
    return records.cents(db.reference(conn, "company")["payout_approval_limit"])


def _check_thread(row: sqlite3.Row, thread_id: str) -> None:
    _require(row["thread_id"] == thread_id, "Another run holds this claim")


@router.post("/start", operation_id="start_claim")
def start_claim(claim_id: str, body: StartInput, conn: Db) -> Claim:
    """Take a waiting claim into progress on a thread."""
    records.claim_row(conn, claim_id)
    started = conn.execute(
        "UPDATE claims SET status = 'in_progress', thread_id = ?"
        " WHERE claim_id = ? AND status = 'waiting'",
        (body.thread_id, claim_id),
    )
    _require(started.rowcount == 1, f"Claim {claim_id} is not waiting")
    return records.claim(conn, claim_id)


@router.post("/release", operation_id="release_claim")
def release_claim(claim_id: str, body: StartInput, conn: Db) -> Claim:
    """Put a claim in progress back in the queue."""
    row = records.claim_row(conn, claim_id)
    _check_thread(row, body.thread_id)
    _require(row["status"] == "in_progress", f"Claim {claim_id} is not in progress")
    conn.execute("UPDATE claims SET status = 'waiting' WHERE claim_id = ?", (claim_id,))
    return records.claim(conn, claim_id)


@router.post("/steps", operation_id="add_step")
def add_step(claim_id: str, body: StepInput, conn: Db) -> Step:
    """Record one step the agent took on a claim."""
    _check_thread(records.claim_row(conn, claim_id), body.thread_id)
    step = Step(kind=body.kind, title=body.title, detail=body.detail, at=_now())
    conn.execute(
        "INSERT INTO steps (claim_id, thread_id, kind, title, detail, at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (claim_id, body.thread_id, step.kind, step.title, step.detail, step.at),
    )
    return step


@router.get("/steps", operation_id="list_steps")
def list_steps(claim_id: str, conn: Db) -> list[Step]:
    """List the steps of the latest run on a claim."""
    thread_id = records.claim_row(conn, claim_id)["thread_id"]
    rows = conn.execute(
        "SELECT kind, title, detail, at FROM steps"
        " WHERE claim_id = ? AND thread_id = ? ORDER BY step_id",
        (claim_id, thread_id),
    ).fetchall()
    return [Step.model_validate(dict(row)) for row in rows]


def _check_payout(row: sqlite3.Row, body: DecisionInput) -> int:
    payout = records.cents(body.payout)
    if body.decision != "approve":
        _require(payout == 0, "A decline or a referral has a payout of 0")
        return payout
    claimed = records.cents(json.loads(row["data"])["amount_claimed"])
    _require(payout > 0, "An approval needs a payout above 0")
    _require(payout <= claimed, "The payout is more than the amount claimed")
    return payout


@router.post("/decision", operation_id="record_decision")
def record_decision(claim_id: str, body: DecisionInput, conn: Db) -> Claim:
    """Record the decision on a claim in progress."""
    row = records.claim_row(conn, claim_id)
    _check_thread(row, body.thread_id)
    payout = _check_payout(row, body)
    status = "awaiting_signoff" if payout > _limit_cents(conn) else "decided"
    recorded = conn.execute(
        "UPDATE claims SET status = ?, decision = ?, payout_cents = ?,"
        " section = ?, reason = ?, decided_at = ?"
        " WHERE claim_id = ? AND status = 'in_progress'",
        (status, body.decision, payout, body.section, body.reason, _now(), claim_id),
    )
    _require(recorded.rowcount == 1, f"Claim {claim_id} is not in progress")
    return records.claim(conn, claim_id)


def _pay(conn: sqlite3.Connection, claim_id: str, amount: int) -> None:
    """Pay a claim, if every rule allows it. The only way money is paid."""
    row = records.claim_row(conn, claim_id)
    _require(row["decision"] == "approve", f"Claim {claim_id} is not approved")
    _require(amount == row["payout_cents"], "The amount is not the approved payout")
    _require(
        amount <= _limit_cents(conn) or row["signed_off_by"] is not None,
        "This payout needs a handler's sign-off before it can be paid",
    )
    paid = conn.execute(
        "UPDATE claims SET paid_cents = ?, paid_at = ?"
        " WHERE claim_id = ? AND paid_cents IS NULL",
        (amount, _now(), claim_id),
    )
    _require(paid.rowcount == 1, f"Claim {claim_id} has already been paid")


@router.post("/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, body: PaymentInput, conn: Db) -> Claim:
    """Pay an approved claim."""
    _pay(conn, claim_id, records.cents(body.amount))
    return records.claim(conn, claim_id)


@router.post("/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, body: SignOffInput, conn: Db) -> Claim:
    """Sign off a payout over the limit and release its payment."""
    row = records.claim_row(conn, claim_id)
    handler = next(
        (
            h
            for h in db.reference(conn, "handlers")
            if h["handler_id"] == body.handler_id
        ),
        None,
    )
    if handler is None:
        raise HTTPException(404, f"There is no handler {body.handler_id}")
    _require(handler["can_approve_over_limit"], f"{handler['name']} cannot sign off")
    signed = conn.execute(
        "UPDATE claims SET status = 'decided', signed_off_by = ?, signed_off_at = ?"
        " WHERE claim_id = ? AND status = 'awaiting_signoff'",
        (body.handler_id, _now(), claim_id),
    )
    _require(signed.rowcount == 1, f"Claim {claim_id} is not awaiting sign-off")
    _pay(conn, claim_id, row["payout_cents"])
    return records.claim(conn, claim_id)
