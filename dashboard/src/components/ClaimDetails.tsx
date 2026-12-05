import type { Claim } from "../api";
import { label, money } from "../format";

export function ClaimDetails({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <>
      <section className="panel">
        <h2>Claim</h2>
        <dl>
          <dt>Type</dt>
          <dd>{label(claim.claim_type)}</dd>
          <dt>Incident</dt>
          <dd>
            {claim.incident_date}, {claim.incident_location}
          </dd>
          <dt>Filed</dt>
          <dd>{claim.submitted_on}</dd>
        </dl>
        <p>{claim.story}</p>
      </section>
      <section className="panel">
        <h2>Items claimed</h2>
        <table>
          <tbody>
            {claim.items.map((item) => (
              <tr key={item.description}>
                <td>{item.description}</td>
                <td>{label(item.category)}</td>
                <td className="money">{money(item.amount)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={2}>Total claimed</th>
              <th className="money">{money(claim.amount_claimed)}</th>
            </tr>
          </tfoot>
        </table>
      </section>
      <section className="panel">
        <h2>Documents</h2>
        {claim.documents.map((document) => (
          <article key={document.name}>
            <h3>{document.name}</h3>
            <p className="prose">{document.content}</p>
          </article>
        ))}
      </section>
    </>
  );
}
