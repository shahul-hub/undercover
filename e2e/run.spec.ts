import { expect, test } from "@playwright/test";

// These tests stand in for the queue agent by calling the API through the
// dashboard's proxy, and watch the pages update without a reload.

test.describe.configure({ mode: "serial" });

test("the queue says there is no run yet, with five state tiles", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText(/No run yet/)).toBeVisible();
  await expect(page.locator(".tile")).toHaveCount(5);
});

test("the queue page shows the to-do list as the run goes", async ({
  page,
  request,
}) => {
  const started = await request.post("/api/runs", { data: { cap: 5 } });
  const { run_id } = (await started.json()) as { run_id: string };
  const todos = (states: string[]) => ({
    items: ["CLM-1006", "CLM-1007", "CLM-1008"].map((text, index) => ({
      text,
      state: states[index],
    })),
  });
  const save = async (states: string[]) => {
    const response = await request.put(`/api/runs/${run_id}/todos`, {
      data: todos(states),
    });
    expect(response.ok()).toBe(true);
  };

  await save(["to_do", "to_do", "to_do"]);
  await page.goto("/");
  const list = page.getByRole("list", { name: "To-do list" });
  await expect(page.getByText("Running")).toBeVisible();
  await expect(page.getByText("Capped at 5 claims")).toBeVisible();
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(list.getByText("To do")).toHaveCount(3);

  await save(["done", "in_progress", "to_do"]);
  await expect(list.getByText("Done")).toBeVisible();
  await expect(list.getByText("In progress")).toBeVisible();
  await expect(list.getByText("To do")).toHaveCount(1);

  await request.post(`/api/runs/${run_id}/finish`, {
    data: { summary: "Worked one claim." },
  });
  await expect(page.getByText("Finished")).toBeVisible();
  await expect(page.getByText("Worked one claim.")).toBeVisible();
});

test("the claim page shows what the agent read", async ({ page, request }) => {
  await request.post("/api/claims/CLM-1004/start", {
    data: { thread_id: "e2e-3" },
  });
  await page.goto("/claims/CLM-1004");
  await expect(page.getByText("Nothing yet.")).toBeVisible();

  const read = await request.post("/api/claims/CLM-1004/reads", {
    data: { document: "claims_manual", section: 9 },
  });
  expect(read.ok()).toBe(true);
  await expect(
    page.getByText("Claims manual section 9, Repeat claims"),
  ).toBeVisible();
});

test("a claim that fails twice is left for a handler", async ({
  page,
  request,
}) => {
  for (const attempt of ["first", "second"]) {
    const thread = `e2e-${attempt}`;
    await request.post("/api/claims/CLM-1005/start", {
      data: { thread_id: thread },
    });
    const failed = await request.post("/api/claims/CLM-1005/fail", {
      data: { reason: `The ${attempt} attempt timed out` },
    });
    expect(failed.ok()).toBe(true);
  }

  await page.goto("/");
  const row = page.getByRole("row").filter({ hasText: "CLM-1005" });
  await expect(row.getByText("Left for a handler")).toBeVisible();
  await expect(page.getByLabel("Left for a handler: 1")).toBeVisible();

  await page.goto("/claims/CLM-1005");
  await expect(page.getByText("Failed attempts")).toBeVisible();
  await expect(page.getByText("The second attempt timed out")).toBeVisible();
});
