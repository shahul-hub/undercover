import type { DecisionKind, Status, TodoState } from "../api";
import { decisionLabels, statusLabels, todoLabels } from "../format";

export function StatusChip({ status }: Readonly<{ status: Status }>) {
  return (
    <span className={`chip status-${status}`}>{statusLabels[status]}</span>
  );
}

export function DecisionChip({
  decision,
}: Readonly<{ decision: DecisionKind }>) {
  return (
    <span className={`chip decision-${decision}`}>
      {decisionLabels[decision]}
    </span>
  );
}

export function TodoChip({ state }: Readonly<{ state: TodoState }>) {
  return <span className={`chip todo-${state}`}>{todoLabels[state]}</span>;
}
