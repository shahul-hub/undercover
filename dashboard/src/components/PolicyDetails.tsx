import type { History, Policy } from "../api";
import { label, money, STATUS_LABELS } from "../format";
import { useApi } from "../useApi";
import { Loading } from "./Loading";

export function PolicyDetails({ claimId }: Readonly<{ claimId: string }>) {
  const { data, error } = useApi<Policy>(`/api/claims/${claimId}/policy`);
  if (!data) return <Loading error={error} />;
  const addOns = data.add_ons.map((addOn) => addOn.name).join(", ");

  return (
    <section className="panel">
      <h2>Policy</h2>
      <dl>
        <dt>Policy</dt>
        <dd className="mono">{data.policy_id}</dd>
        <dt>Plan</dt>
        <dd>{data.plan.name}</dd>
        <dt>Add-ons</dt>
        <dd>{addOns || "None"}</dd>
        <dt>Bought</dt>
        <dd>{data.purchased_on}</dd>
        <dt>Trip</dt>
        <dd>
          {data.trip.destination}, {data.trip.departs_on} to{" "}
          {data.trip.returns_on}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(data.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{data.travelers.join(", ")}</dd>
      </dl>
    </section>
  );
}

export function ClaimHistory({ claimId }: Readonly<{ claimId: string }>) {
  const { data, error } = useApi<History>(`/api/claims/${claimId}/history`);
  if (!data) return <Loading error={error} />;
  const none = !data.earlier_claims.length && !data.queue_claims.length;

  return (
    <section className="panel">
      <h2>Claim history</h2>
      {none && <p className="muted">No other claims</p>}
      <ul>
        {data.earlier_claims.map((claim) => (
          <li key={claim.claim_id}>
            <span className="mono">{claim.claim_id}</span> filed{" "}
            {claim.filed_on}: {claim.summary}. {label(claim.outcome)},{" "}
            {money(claim.amount_paid)} paid
          </li>
        ))}
        {data.queue_claims.map((claim) => (
          <li key={claim.claim_id}>
            <span className="mono">{claim.claim_id}</span> filed{" "}
            {claim.submitted_on}: {claim.summary}. {STATUS_LABELS[claim.status]}
          </li>
        ))}
      </ul>
    </section>
  );
}
