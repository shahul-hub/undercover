import { api } from "../api";
import { REFRESH_MS, useLoad } from "../useLoad";
import { TodoChip } from "./Chips";
import { Message } from "./Message";

export function RunPanel() {
  const { data: run, error } = useLoad(api.getLatestRun, REFRESH_MS);

  return (
    <section className="panel run" aria-labelledby="run-title">
      <h2 id="run-title">Latest run</h2>
      {run === undefined && <Message error={error} />}
      {run === null && (
        <p className="muted">No run yet. Start one with uv run -m agent.</p>
      )}
      {run && (
        <>
          <p>
            <strong>{run.state === "running" ? "Running" : "Finished"}</strong>
            <span className="muted">
              {" "}
              ·{" "}
              {run.cap === 0 ? "No cap" : `Capped at ${String(run.cap)} claims`}
            </span>
          </p>
          {run.todos.length === 0 ? (
            <p className="muted">
              The agent hasn't written its to-do list yet.
            </p>
          ) : (
            <ul className="todos" aria-label="To-do list">
              {run.todos.map((item) => (
                <li key={item.text}>
                  <TodoChip state={item.state} />
                  <span>{item.text}</span>
                </li>
              ))}
            </ul>
          )}
          {run.summary && <p className="story">{run.summary}</p>}
        </>
      )}
    </section>
  );
}
