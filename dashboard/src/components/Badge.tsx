import type { Status, Verdict } from "../api";
import { label, STATUS_LABELS } from "../format";

export function StatusBadge({ status }: Readonly<{ status: Status }>) {
  return <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>;
}

export function VerdictBadge({ verdict }: Readonly<{ verdict: Verdict }>) {
  return <span className={`badge ${verdict}`}>{label(verdict)}</span>;
}
