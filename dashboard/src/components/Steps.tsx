import type { Step } from "../api";
import { label, time } from "../format";
import { POLL_MS, useApi } from "../useApi";
import { Loading } from "./Loading";

const KINDS: Record<Step["kind"], string> = {
  message: "Said",
  tool_call: "Called",
  tool_result: "Result of",
  error: "Problem",
};

function StepItem({ step }: Readonly<{ step: Step }>) {
  const heading = (
    <>
      <span className={`badge ${step.kind}`}>{KINDS[step.kind]}</span>{" "}
      <strong>{label(step.title)}</strong>{" "}
      <span className="muted">{time(step.at)}</span>
    </>
  );
  if (step.kind === "message" || step.kind === "error")
    return (
      <li>
        {heading}
        <p className="prose">{step.detail}</p>
      </li>
    );
  return (
    <li>
      <details>
        <summary>{heading}</summary>
        <pre>{step.detail}</pre>
      </details>
    </li>
  );
}

export function Steps({ claimId }: Readonly<{ claimId: string }>) {
  const { data, error } = useApi<Step[]>(
    `/api/claims/${claimId}/steps`,
    POLL_MS,
  );
  if (!data) return <Loading error={error} />;

  return (
    <section className="panel" aria-label="Agent steps">
      <h2>Agent steps</h2>
      {data.length === 0 && <p className="muted">No steps yet</p>}
      <ol className="steps">
        {data.map((step, index) => (
          <StepItem key={index} step={step} />
        ))}
      </ol>
    </section>
  );
}
