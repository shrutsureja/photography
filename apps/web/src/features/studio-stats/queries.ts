import { useQuery } from '@tanstack/react-query';

import { studioKeys } from '@/features/studio-api/keys';
import type { Stats } from '@/features/studio-api/types';
import { apiRequest } from '@/lib/api/client';

const REFRESH_MS = 30_000;

export function useStats(eventId: string) {
  return useQuery({
    queryKey: studioKeys.stats(eventId),
    queryFn: ({ signal }) => apiRequest<Stats>(`/events/${eventId}/stats`, { signal }),
    // Numbers move while guests are using the event.
    refetchInterval: REFRESH_MS,
  });
}
