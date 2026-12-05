"""The shapes the API takes and returns."""

from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["waiting", "in_progress", "awaiting_signoff", "decided"]
Verdict = Literal["approve", "decline", "refer"]
StepKind = Literal["message", "tool_call", "tool_result", "error"]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: Verdict
    payout: float
    section: str
    reason: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class SignOff(BaseModel):
    handler_id: str
    handler_name: str
    signed_off_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    claim_type: str
    summary: str
    amount_claimed: float
    status: Status
    decision: Verdict | None
    payout: float | None
    paid: bool


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[Document]
    status: Status
    decision: Decision | None
    payment: Payment | None
    sign_off: SignOff | None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class AddOn(BaseModel):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None


class Plan(BaseModel):
    plan: str
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class Policy(BaseModel):
    policy_id: str
    purchased_on: str
    status: str
    trip: Trip
    travelers: list[str]
    plan: Plan
    add_ons: list[AddOn]
    deductible_applies_to: list[str]


class EarlierClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class QueueClaim(BaseModel):
    claim_id: str
    submitted_on: str
    incident_date: str
    claim_type: str
    summary: str
    status: Status
    decision: Verdict | None
    payout: float | None


class History(BaseModel):
    earlier_claims: list[EarlierClaim]
    queue_claims: list[QueueClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Text(BaseModel):
    text: str


class Step(BaseModel):
    kind: StepKind
    title: str
    detail: str
    at: str


class StartInput(BaseModel):
    thread_id: str = Field(min_length=1)


class StepInput(BaseModel):
    thread_id: str
    kind: StepKind
    title: str
    detail: str


class DecisionInput(BaseModel):
    thread_id: str
    decision: Verdict
    payout: float = Field(ge=0, allow_inf_nan=False)
    section: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class PaymentInput(BaseModel):
    amount: float = Field(gt=0, allow_inf_nan=False)


class SignOffInput(BaseModel):
    handler_id: str
