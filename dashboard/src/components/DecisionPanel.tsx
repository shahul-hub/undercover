import type { Claim } from "../api";
import { money, time } from "../format";
import { VerdictBadge } from "./Badge";

function paymentText(claim: Claim): string {
  if (claim.payment)
    return `Paid ${money(claim.payment.amount)} on ${time(claim.payment.paid_at)}`;
  if (claim.status === "awaiting_signoff") return "Held until sign-off";
  return "Not paid";
}

export function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { decision, sign_off: signOff } = claim;

  return (
    <section className="panel" aria-label="Decision">
      <h2>Decision</h2>
      {decision ? (
        <>
          <p>
            <VerdictBadge verdict={decision.decision} />
          </p>
          <dl>
            <dt>Payout</dt>
            <dd className="mono">{money(decision.payout)}</dd>
            <dt>Section</dt>
            <dd>{decision.section}</dd>
            <dt>Decided on</dt>
            <dd>{time(decision.decided_at)}</dd>
            {decision.decision === "approve" && (
              <>
                <dt>Payment</dt>
                <dd>{paymentText(claim)}</dd>
              </>
            )}
            {signOff && (
              <>
                <dt>Signed off</dt>
                <dd>
                  {signOff.handler_name}, {time(signOff.signed_off_at)}
                </dd>
              </>
            )}
          </dl>
          <p>{decision.reason}</p>
        </>
      ) : (
        <p className="muted">No decision yet</p>
      )}
    </section>
  );
}
