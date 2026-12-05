import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";
import type { Claim } from "./api";
import { routes } from "./routes";

export const CLAIM: Claim = {
  claim_id: "CLM-1002",
  policy_id: "POL-2002",
  customer_id: "CUS-3002",
  claim_type: "baggage",
  submitted_on: "2026-07-20",
  incident_date: "2026-06-21",
  incident_location: "Frankfurt, Germany",
  summary: "Suitcase lost",
  story: "My suitcase never arrived.",
  items: [{ description: "Wool suit", category: "clothing", amount: 420 }],
  amount_claimed: 1150,
  documents: [
    { name: "Loss report", type: "carrier_report", content: "Lost." },
  ],
  status: "waiting",
  decision: null,
  payment: null,
  sign_off: null,
};

export const API: Record<string, unknown> = {
  "/api/claims": [
    { ...CLAIM, decision: null, payout: null, paid: false },
    {
      ...CLAIM,
      claim_id: "CLM-1003",
      status: "decided",
      decision: "approve",
      payout: 1250,
      paid: true,
    },
  ],
  "/api/claims/CLM-1002": CLAIM,
  "/api/claims/CLM-1002/policy": {
    policy_id: "POL-2002",
    purchased_on: "2026-05-11",
    trip: {
      destination: "Prague",
      departs_on: "2026-06-20",
      returns_on: "2026-06-29",
      trip_cost: 2650,
    },
    travelers: ["Tom Becker"],
    plan: { name: "UnderCover Premium" },
    add_ons: [],
  },
  "/api/claims/CLM-1002/history": {
    earlier_claims: [
      {
        claim_id: "CLM-0238",
        filed_on: "2023-05-08",
        summary: "Seven hour delay",
        outcome: "approved",
        amount_paid: 215,
      },
    ],
    queue_claims: [],
  },
  "/api/agent/instructions": { text: "You are the UnderCover Agent." },
};

/** Answers fetch from a table of paths, which a test can change as it goes. */
export function stubApi(api: Record<string, unknown>) {
  const fetch = vi.fn((path: string) =>
    Promise.resolve(
      path in api
        ? Response.json(api[path])
        : new Response("{}", { status: 404 }),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

export function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return render(<RouterProvider router={router} />);
}
