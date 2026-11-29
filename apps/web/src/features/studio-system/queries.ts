import { useQuery } from '@tanstack/react-query';

import { studioKeys } from '@/features/studio-api/keys';
import type { OpsStatus } from '@/features/studio-api/types';
import { apiRequest } from '@/lib/api/client';

const REFRESH_MS = 10_000;

export function useOpsStatus() {
  return useQuery({
    queryKey: studioKeys.ops,
    queryFn: ({ signal }) => apiRequest<OpsStatus>('/ops/status', { signal }),
    refetchInterval: REFRESH_MS,
    staleTime: 0,
  });
}
