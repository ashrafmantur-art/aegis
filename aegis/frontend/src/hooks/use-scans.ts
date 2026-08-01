"use client";

import { useCallback, useEffect, useState } from "react";
import { scanApi, ApiError } from "@/lib/api";
import type { ScanListResponse } from "@/lib/types";

export function useScanList(page = 1, pageSize = 50) {
  const [data, setData] = useState<ScanListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await scanApi.list(page, pageSize);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load scans.");
    } finally {
      setIsLoading(false);
    }
  }, [page, pageSize]);

  useEffect(() => {
    load();
  }, [load]);

  return { data, error, isLoading, refetch: load };
}
