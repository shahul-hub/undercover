"""The policy wording and the claims manual, which the agent looks up by section."""

from fastapi import APIRouter, HTTPException

from backend.models import ReadRequest, Section, SectionRef
from backend.shared import Database, find_claim

router = APIRouter()


@router.get("/api/sections", operation_id="list_sections")
def list_sections(db: Database) -> list[SectionRef]:
    """List the sections of the policy wording and the claims manual."""
    rows = db.execute(
        "SELECT document, section, title FROM documents ORDER BY document DESC, section"
    ).fetchall()
    return [SectionRef(**dict(row)) for row in rows]


@router.post("/api/claims/{claim_id}/reads", operation_id="read_section")
def read_section(claim_id: str, request: ReadRequest, db: Database) -> Section:
    """Read one section for a claim in progress, and record that it was read."""
    if find_claim(db, claim_id)["status"] != "in_progress":
        raise HTTPException(409, f"Claim {claim_id} is not in progress")
    row = db.execute(
        "SELECT * FROM documents WHERE document = ? AND section = ?",
        (request.document, request.section),
    ).fetchone()
    if row is None:
        raise HTTPException(
            404, f"Section {request.section} of {request.document} not found"
        )
    db.execute(
        "INSERT OR IGNORE INTO reads (claim_id, document, section) VALUES (?, ?, ?)",
        (claim_id, request.document, request.section),
    )
    return Section(**dict(row))
