import { useState } from "react";
import { type Claim, type Handler, postJson } from "../api";
import { money } from "../format";
import { useApi } from "../useApi";
import { Loading } from "./Loading";

export function SignOff({ claim }: Readonly<{ claim: Claim }>) {
  const { data, error } = useApi<Handler[]>("/api/handlers");
  const [handlerId, setHandlerId] = useState("");
  const [sending, setSending] = useState(false);
  const [refusal, setRefusal] = useState("");
  if (!data) return <Loading error={error} />;

  const signOff = async () => {
    setSending(true);
    setRefusal("");
    try {
      await postJson(`/api/claims/${claim.claim_id}/sign-off`, {
        handler_id: handlerId,
      });
    } catch (reason) {
      setRefusal((reason as Error).message);
      setSending(false);
    }
  };

  return (
    <section className="panel" aria-label="Sign-off">
      <h2>Sign-off needed</h2>
      <p>
        The payout of <strong>{money(claim.decision?.payout ?? 0)}</strong> is
        held until a handler signs off.
      </p>
      <select
        aria-label="Handler"
        value={handlerId}
        onChange={(event) => {
          setHandlerId(event.target.value);
        }}
      >
        <option value="">Choose a handler</option>
        {data
          .filter((handler) => handler.can_approve_over_limit)
          .map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
      </select>
      <button
        type="button"
        disabled={!handlerId || sending}
        onClick={() => void signOff()}
      >
        Sign off and pay
      </button>
      {refusal && (
        <p className="alert" role="alert">
          {refusal}
        </p>
      )}
    </section>
  );
}
