"""The policy wording, the agent's instructions and the handlers."""

import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends

from backend import db
from backend.models import Handler, Text

INSTRUCTIONS = Path(__file__).resolve().parent.parent / "instructions.md"

router = APIRouter(prefix="/api")
Db = Annotated[sqlite3.Connection, Depends(db.get_db)]


@router.get("/policy-wording", operation_id="get_policy_wording")
def get_policy_wording(conn: Db) -> Text:
    """Get the policy wording."""
    return Text(text=db.reference(conn, "wording"))


@router.get("/agent/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the agent's instructions."""
    return Text(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@router.get("/handlers", operation_id="list_handlers")
def list_handlers(conn: Db) -> list[Handler]:
    """List the claims handlers."""
    return [Handler.model_validate(h) for h in db.reference(conn, "handlers")]
