import { useEffect, useState } from "react";
import { getJson } from "./api";

interface Result<T> {
  data: T | undefined;
  error: string;
}

export function useApi<T>(path: string): Result<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    getJson<T>(path).then(
      (result) => {
        if (current) setData(result);
      },
      (reason: unknown) => {
        if (current) setError((reason as Error).message);
      },
    );
    return () => {
      current = false;
    };
  }, [path]);

  return { data, error };
}
