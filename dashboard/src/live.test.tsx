import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { API, CLAIM, renderAt, stubApi } from "./testing";
import { POLL_MS } from "./useApi";

const PATH = "/api/claims/CLM-1002";
const HELD = {
  ...CLAIM,
  status: "awaiting_signoff",
  decision: {
    decision: "approve",
    payout: 1150,
    section: "5. Baggage",
    reason: "The loss is covered.",
    decided_at: "2026-07-21T10:00:00+00:00",
  },
};
const STEP = { title: "read_claim", detail: "{}", at: "2026-07-21T10:00:00Z" };

function api(claim: unknown): Record<string, unknown> {
  return {
    ...API,
    [PATH]: claim,
    [`${PATH}/steps`]: [],
    "/api/handlers": [
      { handler_id: "HND-01", name: "Dana", can_approve_over_limit: true },
    ],
  };
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("adds the agent's steps as they arrive", async () => {
  const table = api(CLAIM);
  stubApi(table);
  renderAt("/claims/CLM-1002");
  expect(await screen.findByText("No steps yet")).toBeDefined();

  table[`${PATH}/steps`] = [
    { ...STEP, kind: "tool_call" },
    { ...STEP, kind: "error", title: "Run failed", detail: "model down" },
  ];
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(screen.getByText("Read claim")).toBeDefined();
  expect(screen.getByText("model down")).toBeDefined();
});

async function signOffAsDana() {
  renderAt("/claims/CLM-1002");
  const button = await screen.findByRole("button", {
    name: "Sign off and pay",
  });
  expect(button).toHaveProperty("disabled", true);
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(button);
}

it("sends the sign-off with the chosen handler", async () => {
  const fetch = stubApi({ ...api(HELD), [`${PATH}/sign-off`]: {} });
  await signOffAsDana();
  expect(fetch).toHaveBeenCalledWith(
    `${PATH}/sign-off`,
    expect.objectContaining({ body: '{"handler_id":"HND-01"}' }),
  );
});

it("shows why a sign-off was refused", async () => {
  const fetch = stubApi(api(HELD));
  const answer = fetch.getMockImplementation();
  fetch.mockImplementation((path: string) =>
    path.endsWith("sign-off")
      ? Promise.resolve(
          Response.json({ detail: "Not awaiting sign-off" }, { status: 409 }),
        )
      : (answer?.(path) ?? Promise.reject(new Error("no stub"))),
  );
  await signOffAsDana();
  expect(await screen.findByText("Not awaiting sign-off")).toBeDefined();
});
