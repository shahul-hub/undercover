import type { Text } from "../api";
import { Loading } from "../components/Loading";
import { useApi } from "../useApi";

export function Instructions() {
  const { data, error } = useApi<Text>("/api/agent/instructions");
  if (!data) return <Loading error={error} />;

  return (
    <>
      <h1>Agent instructions</h1>
      <p className="muted">Read only</p>
      <div className="panel prose">{data.text}</div>
    </>
  );
}
