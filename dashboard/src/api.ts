export type Status = "waiting" | "in_progress" | "awaiting_signoff" | "decided";
export type Verdict = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  claim_type: string;
  summary: string;
  amount_claimed: number;
  status: Status;
  decision: Verdict | null;
  payout: number | null;
  paid: boolean;
}

export interface Claim {
  claim_id: string;
  policy_id: string;
  customer_id: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: { description: string; category: string; amount: number }[];
  amount_claimed: number;
  documents: { name: string; type: string; content: string }[];
  status: Status;
  decision: {
    decision: Verdict;
    payout: number;
    section: string;
    reason: string;
    decided_at: string;
  } | null;
  payment: { amount: number; paid_at: string } | null;
  sign_off: {
    handler_id: string;
    handler_name: string;
    signed_off_at: string;
  } | null;
}

export interface Policy {
  policy_id: string;
  purchased_on: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
  plan: { name: string };
  add_ons: { name: string }[];
}

export interface History {
  earlier_claims: {
    claim_id: string;
    filed_on: string;
    summary: string;
    outcome: string;
    amount_paid: number;
  }[];
  queue_claims: {
    claim_id: string;
    submitted_on: string;
    summary: string;
    status: Status;
  }[];
}

export interface Handler {
  handler_id: string;
  name: string;
  can_approve_over_limit: boolean;
}

export interface Step {
  kind: "message" | "tool_call" | "tool_result" | "error";
  title: string;
  detail: string;
  at: string;
}

export interface Text {
  text: string;
}

export async function postJson(path: string, body: unknown): Promise<void> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const { detail } = (await response.json()) as { detail: string };
    throw new Error(detail);
  }
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok)
    throw new Error(
      response.status === 404 ? "Not found" : "Cannot reach the backend",
    );
  return (await response.json()) as T;
}
