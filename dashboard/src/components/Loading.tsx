export function Loading({ error }: Readonly<{ error: string }>) {
  if (!error) return <p className="muted">Loading</p>;
  return (
    <p className="alert" role="alert">
      {error}
    </p>
  );
}
