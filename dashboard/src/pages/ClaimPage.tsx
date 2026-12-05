import { useParams } from "react-router";
import type { Claim } from "../api";
import { StatusBadge } from "../components/Badge";
import { ClaimDetails } from "../components/ClaimDetails";
import { DecisionPanel } from "../components/DecisionPanel";
import { Loading } from "../components/Loading";
import { ClaimHistory, PolicyDetails } from "../components/PolicyDetails";
import { SignOff } from "../components/SignOff";
import { Steps } from "../components/Steps";
import { POLL_MS, useApi } from "../useApi";

function ClaimView({ claimId }: Readonly<{ claimId: string }>) {
  const { data, error } = useApi<Claim>(`/api/claims/${claimId}`, POLL_MS);
  if (!data) return <Loading error={error} />;

  return (
    <>
      <h1>
        <span className="mono">{data.claim_id}</span> {data.summary}
      </h1>
      <p>
        <StatusBadge status={data.status} />
      </p>
      {error && <Loading error={error} />}
      {data.status === "awaiting_signoff" && <SignOff claim={data} />}
      <DecisionPanel claim={data} />
      <Steps claimId={claimId} />
      <ClaimDetails claim={data} />
      <PolicyDetails claimId={claimId} />
      <ClaimHistory claimId={claimId} />
    </>
  );
}

export function ClaimPage() {
  const { claimId = "" } = useParams();
  return <ClaimView key={claimId} claimId={claimId} />;
}
