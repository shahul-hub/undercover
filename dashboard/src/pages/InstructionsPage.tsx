import { api } from "../api";
import { Message } from "../components/Message";
import { useLoad } from "../useLoad";

export function InstructionsPage() {
  const { data, error } = useLoad(api.getInstructions);

  return (
    <>
      <h1>Agent instructions</h1>
      <p className="lead">
        What the agent reads before it works the queue and before it works a
        claim. It looks up the policy wording and the claims manual as it goes.
        This page is read only.
      </p>
      {data ? (
        <>
          <section className="panel" aria-label="Working the queue">
            <pre className="instructions">{data.queue}</pre>
          </section>
          <section className="panel" aria-label="Working a claim">
            <pre className="instructions">{data.claim}</pre>
          </section>
        </>
      ) : (
        <section className="panel">
          <Message error={error} />
        </section>
      )}
    </>
  );
}
