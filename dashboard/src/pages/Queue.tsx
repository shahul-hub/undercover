import { Link } from "react-router";
import type { ClaimSummary, Status } from "../api";
import { StatusBadge, VerdictBadge } from "../components/Badge";
import { Loading } from "../components/Loading";
import { label, money } from "../format";
import { POLL_MS, useApi } from "../useApi";

const STATES: Status[] = [
  "waiting",
  "in_progress",
  "awaiting_signoff",
  "decided",
];

function Row({ claim }: Readonly<{ claim: ClaimSummary }>) {
  return (
    <tr>
      <td className="mono">
        <Link to={`/claims/${claim.claim_id}`}>{claim.claim_id}</Link>
      </td>
      <td>{label(claim.claim_type)}</td>
      <td>{claim.summary}</td>
      <td className="money">{money(claim.amount_claimed)}</td>
      <td>
        <StatusBadge status={claim.status} />
      </td>
      <td>{claim.decision && <VerdictBadge verdict={claim.decision} />}</td>
      <td className="money">
        {claim.decision === "approve" && money(claim.payout ?? 0)}
        {claim.paid && <div className="muted">Paid</div>}
      </td>
    </tr>
  );
}

export function Queue() {
  const { data, error } = useApi<ClaimSummary[]>("/api/claims", POLL_MS);
  if (!data) return <Loading error={error} />;

  return (
    <>
      <h1>Claims queue</h1>
      {error && <Loading error={error} />}
      <div className="counts">
        {STATES.map((status) => (
          <section className="panel" key={status} aria-label={status}>
            <StatusBadge status={status} />
            <p>{data.filter((claim) => claim.status === status).length}</p>
          </section>
        ))}
      </div>
      <div className="panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Type</th>
              <th>Summary</th>
              <th className="money">Claimed</th>
              <th>State</th>
              <th>Decision</th>
              <th className="money">Payout</th>
            </tr>
          </thead>
          <tbody>
            {data.map((claim) => (
              <Row key={claim.claim_id} claim={claim} />
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
