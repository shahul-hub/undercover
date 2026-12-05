import { type APIRequestContext, expect, test } from "@playwright/test";

const THREAD = "e2e";

/** Drives a claim through the API, in place of the agent and its model. */
async function send(request: APIRequestContext, path: string, data: object) {
  const response = await request.post(`/api/claims/${path}`, { data });
  expect(response.ok()).toBeTruthy();
}

function start(request: APIRequestContext, claimId: string) {
  return send(request, `${claimId}/start`, { thread_id: THREAD });
}

function approve(request: APIRequestContext, claimId: string, payout: number) {
  return send(request, `${claimId}/decision`, {
    thread_id: THREAD,
    decision: "approve",
    payout,
    section: "5. Baggage and Personal Effects",
    reason: "The loss is covered. The documents support it.",
  });
}

test("a claim page follows the agent as it works", async ({
  page,
  request,
}) => {
  await page.goto("/#/claims/CLM-1004");
  const decision = page.getByRole("region", { name: "Decision" });
  await expect(page.getByText("Waiting", { exact: true })).toBeVisible();

  await start(request, "CLM-1004");
  await expect(page.getByText("In progress")).toBeVisible();
  await send(request, "CLM-1004/steps", {
    thread_id: THREAD,
    kind: "tool_call",
    title: "read_claim",
    detail: "{}",
  });
  await expect(page.getByText("Read claim")).toBeVisible();

  await approve(request, "CLM-1004", 186);
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
  await expect(decision.getByText("$186.00")).toBeVisible();
});

test("a handler signs off a payout over the limit", async ({
  page,
  request,
}) => {
  await start(request, "CLM-1011");
  await approve(request, "CLM-1011", 1150);
  await page.goto("/#/claims/CLM-1011");
  await expect(page.getByText("Held until sign-off")).toBeVisible();

  await page.getByLabel("Handler").selectOption({ label: "Dana Whitfield" });
  await page.getByRole("button", { name: "Sign off and pay" }).click();

  await expect(page.getByText(/Paid \$1,150\.00/)).toBeVisible();
  await expect(page.getByText(/Dana Whitfield, /)).toBeVisible();
});
