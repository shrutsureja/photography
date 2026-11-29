'use client';

import { useQuery } from '@tanstack/react-query';

import { apiRequest } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';

export type PublicEvent = components['schemas']['PublicEvent'];

const EVENT_STALE_MS = 60_000;

/** Every guest path and cache key of one event starts here. */
export function eventPath(slug: string): `/public/events/${string}` {
  return `/public/events/${encodeURIComponent(slug)}`;
}

export const guestKeys = {
  all: (slug: string) => ['guest', slug] as const,
  event: (slug: string) => ['guest', slug, 'event'] as const,
  session: (slug: string) => ['guest', slug, 'session'] as const,
  /** Everything that shows or names a photo: dropped whenever the session changes. */
  photos: (slug: string) => ['guest', slug, 'photos'] as const,
  browse: (slug: string) => ['guest', slug, 'photos', 'all'] as const,
  matches: (slug: string, searchId: string) => ['guest', slug, 'photos', 'search', searchId] as const,
  matchCount: (slug: string, searchId: string) =>
    ['guest', slug, 'photos', 'count', searchId] as const,
  zip: (slug: string, downloadId: string) => ['guest', slug, 'photos', 'zip', downloadId] as const,
};

export function usePublicEvent(slug: string) {
  return useQuery({
    queryKey: guestKeys.event(slug),
    queryFn: ({ signal }) => apiRequest<PublicEvent>(eventPath(slug), { signal }),
    staleTime: EVENT_STALE_MS,
  });
}
