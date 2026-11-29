'use client';

import { type QueryClient, useQuery } from '@tanstack/react-query';

import { eventPath, guestKeys } from '@/features/events/api';
import { apiRequest, isApiError } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';
import { writeStored } from '@/lib/browser-storage';

export type GuestSession = components['schemas']['GuestSession'];

const SESSION_STALE_MS = 30_000;

/** The ZIP a guest is waiting for survives a reload. It is an id, not a link. */
export function zipStorageKey(slug: string): string {
  return `photo:zip:${slug}`;
}

/** Null when this browser has no session for the event. */
async function fetchSession(slug: string, signal: AbortSignal): Promise<GuestSession | null> {
  try {
    return await apiRequest<GuestSession>(`${eventPath(slug)}/session`, { signal });
  } catch (error) {
    if (isApiError(error, 401)) return null;
    throw error;
  }
}

export function useSession(slug: string) {
  return useQuery({
    queryKey: guestKeys.session(slug),
    queryFn: ({ signal }) => fetchSession(slug, signal),
    staleTime: SESSION_STALE_MS,
  });
}

/** Photos on screen belong to the session that loaded them. */
export function forgetPhotos(client: QueryClient, slug: string): void {
  client.removeQueries({ queryKey: guestKeys.photos(slug) });
}

export function updateSession(
  client: QueryClient,
  slug: string,
  change: Partial<GuestSession>,
): void {
  client.setQueryData<GuestSession | null>(guestKeys.session(slug), (session) =>
    session ? { ...session, ...change } : session,
  );
}

/**
 * Wraps a call that needs a session. When the API says it has ended, the screens notice at once
 * and nothing it had shown is kept.
 */
export async function withSession<T>(
  client: QueryClient,
  slug: string,
  request: Promise<T>,
): Promise<T> {
  try {
    return await request;
  } catch (error) {
    if (isApiError(error, 401)) {
      client.setQueryData(guestKeys.session(slug), null);
    }
    throw error;
  }
}

export function enterEvent(slug: string, body: components['schemas']['EnterRequest']) {
  return apiRequest<GuestSession>(`${eventPath(slug)}/enter`, { method: 'POST', json: body });
}

export function giveConsent(slug: string, consentVersion: string) {
  return apiRequest<GuestSession>(`${eventPath(slug)}/consent`, {
    method: 'POST',
    json: { consent_version: consentVersion },
  });
}

export function unlockEvent(slug: string, code: string) {
  return apiRequest<GuestSession>(`${eventPath(slug)}/unlock`, { method: 'POST', json: { code } });
}

export async function eraseMyData(client: QueryClient, slug: string): Promise<void> {
  await withSession(
    client,
    slug,
    apiRequest<void>(`${eventPath(slug)}/session/data`, { method: 'DELETE' }),
  );
  writeStored(zipStorageKey(slug), null);
  forgetPhotos(client, slug);
  updateSession(client, slug, { consented: false, last_search_id: null });
}
