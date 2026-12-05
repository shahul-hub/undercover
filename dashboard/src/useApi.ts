import { useEffect, useState } from "react";
import { getJson } from "./api";

export const POLL_MS = 2000;

interface Result<T> {
  data: T | undefined;
  error: string;
}

/** Reads a path from the API, and again after each interval if one is given. */
export function useApi<T>(path: string, interval?: number): Result<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    let timer: number | undefined;
    const load = async () => {
      try {
        const result = await getJson<T>(path);
        if (!current) return;
        setData(result);
        setError("");
      } catch (reason) {
        if (!current) return;
        setError((reason as Error).message);
      }
      if (interval) timer = window.setTimeout(() => void load(), interval);
    };
    void load();
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [path, interval]);

  return { data, error };
}
