import { cleanup, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { API, CLAIM, renderAt, stubApi } from "./testing";

beforeEach(() => {
  stubApi(API);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("lists the queue with a count for each state", async () => {
  renderAt("/");
  expect(await screen.findByText("CLM-1003")).toBeDefined();
  expect(screen.getByText("$1,250.00")).toBeDefined();
  const waiting = screen.getByRole("region", { name: "waiting" });
  expect(within(waiting).getByText("1")).toBeDefined();
});

it("shows a claim in full", async () => {
  renderAt("/claims/CLM-1002");
  expect(await screen.findByText("My suitcase never arrived.")).toBeDefined();
  expect(screen.getByText("Wool suit")).toBeDefined();
  expect(screen.getByText("Loss report")).toBeDefined();
  expect(screen.getByText("No decision yet")).toBeDefined();
  expect(await screen.findByText("UnderCover Premium")).toBeDefined();
  expect(await screen.findByText("CLM-0238")).toBeDefined();
});

it("shows a signed off and paid decision", async () => {
  const at = "2026-07-21T10:00:00+00:00";
  stubApi({
    ...API,
    "/api/claims/CLM-1002": {
      ...CLAIM,
      status: "decided",
      decision: {
        decision: "approve",
        payout: 1100,
        section: "5. Baggage",
        reason: "The loss is covered.",
        decided_at: at,
      },
      payment: { amount: 1100, paid_at: at },
      sign_off: {
        handler_id: "HND-01",
        handler_name: "Dana",
        signed_off_at: at,
      },
    },
  });
  renderAt("/claims/CLM-1002");
  expect(await screen.findByText("The loss is covered.")).toBeDefined();
  expect(screen.getByText(/Paid \$1,100\.00/)).toBeDefined();
  expect(screen.getByText(/Dana,/)).toBeDefined();
});

it("shows the instructions with nothing to edit", async () => {
  renderAt("/instructions");
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("says when a claim is not found", async () => {
  renderAt("/claims/CLM-9999");
  expect(await screen.findAllByText("Not found")).not.toHaveLength(0);
});
