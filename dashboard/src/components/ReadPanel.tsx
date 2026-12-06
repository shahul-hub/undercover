import type { SectionRead } from "../api";
import { label } from "../format";

export function ReadPanel({ sections }: Readonly<{ sections: SectionRead[] }>) {
  return (
    <section className="panel" aria-labelledby="read-title">
      <h2 id="read-title">What the agent read</h2>
      {sections.length === 0 ? (
        <p className="muted">Nothing yet.</p>
      ) : (
        <ul className="sections">
          {sections.map((read) => (
            <li key={`${read.document}-${String(read.section)}`}>
              <span className="muted">{label(read.document)}</span> section{" "}
              <span className="mono">{read.section}</span>, {read.title}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
