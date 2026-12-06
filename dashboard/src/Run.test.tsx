import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Run, Step } from "./api";
import { claim, history, policy, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

const run: Run = {
  run_id: "run-1",
  cap: 5,
  state: "running",
  started_at: "2026-12-06T10:00:00+00:00",
  finished_at: null,
  todos: [
    { text: "CLM-1001", state: "done" },
    { text: "CLM-1002", state: "in_progress" },
    { text: "CLM-1003", state: "to_do" },
    { text: "CLM-1004", state: "left_for_handler" },
  ],
  summary: null,
};

it("shows the run's to-do list", async () => {
  stubApi({ "GET /api/claims": [summary], "GET /api/runs/latest": run });
  renderAt("/");
  expect(await screen.findByText("Running")).toBeDefined();
  expect(screen.getByText(/Capped at 5 claims/)).toBeDefined();
  const list = screen.getByRole("list", { name: "To-do list" });
  const items = within(list).getAllByRole("listitem");
  expect(items.map((item) => item.textContent)).toEqual([
    "DoneCLM-1001",
    "In progressCLM-1002",
    "To doCLM-1003",
    "Left for a handlerCLM-1004",
  ]);
});

it("shows a finished run with its summary", async () => {
  stubApi({
    "GET /api/claims": [summary],
    "GET /api/runs/latest": {
      ...run,
      cap: 0,
      state: "finished",
      summary: "Worked 4 claims.",
    },
  });
  renderAt("/");
  expect(await screen.findByText("Finished")).toBeDefined();
  expect(screen.getByText(/No cap/)).toBeDefined();
  expect(screen.getByText("Worked 4 claims.")).toBeDefined();
});

it("says when no run has started", async () => {
  stubApi({ "GET /api/claims": [summary] });
  renderAt("/");
  expect(await screen.findByText(/No run yet/)).toBeDefined();
});

it("says when the to-do list is still empty", async () => {
  stubApi({
    "GET /api/claims": [summary],
    "GET /api/runs/latest": { ...run, todos: [] },
  });
  renderAt("/");
  expect(
    await screen.findByText(/hasn't written its to-do list/),
  ).toBeDefined();
});

it("counts claims left for a handler", async () => {
  stubApi({
    "GET /api/claims": [
      summary,
      { ...summary, claim_id: "CLM-1004", status: "needs_handler" },
    ],
  });
  renderAt("/");
  expect(await screen.findByLabelText("Left for a handler: 1")).toBeDefined();
  expect(screen.getByLabelText("Waiting: 1")).toBeDefined();
  const row = screen.getByRole("row", { name: /CLM-1004/ });
  expect(within(row).getByText("Left for a handler")).toBeDefined();
});

const steps: Step[] = [
  {
    step_id: 1,
    thread_id: "t-1",
    kind: "problem",
    content: "The model timed out",
    created_at: "2026-12-06T10:00:00+00:00",
  },
];

it("shows what the agent read and a failed attempt", async () => {
  stubApi({
    "GET /api/claims/CLM-1002": {
      ...claim,
      attempts: 1,
      sections_read: [
        { document: "claims_manual", section: 9, title: "Repeat claims" },
        { document: "policy_wording", section: 3, title: "Trip Delay" },
      ],
    },
    "GET /api/claims/CLM-1002/steps": steps,
    "GET /api/policies/POL-2002": policy,
    "GET /api/customers/CUS-3002/claims": history,
  });
  renderAt("/claims/CLM-1002");
  const panel = await screen.findByRole("region", {
    name: "What the agent read",
  });
  const read = within(panel).getAllByRole("listitem");
  expect(read.map((item) => item.textContent)).toEqual([
    "Claims manual section 9, Repeat claims",
    "Policy wording section 3, Trip Delay",
  ]);
  expect(screen.getByText("Failed attempts")).toBeDefined();
  expect(await screen.findByText("The model timed out")).toBeDefined();
  expect(screen.getByText("Problem")).toBeDefined();
});

it("says when the agent has read nothing", async () => {
  stubApi({
    "GET /api/claims/CLM-1002": claim,
    "GET /api/claims/CLM-1002/steps": [],
    "GET /api/policies/POL-2002": policy,
    "GET /api/customers/CUS-3002/claims": history,
  });
  renderAt("/claims/CLM-1002");
  expect(await screen.findByText("Nothing yet.")).toBeDefined();
  expect(screen.queryByText("Failed attempts")).toBeNull();
});
