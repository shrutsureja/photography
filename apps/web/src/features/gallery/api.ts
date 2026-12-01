'use client';

import { type InfiniteData, type QueryClient, useInfiniteQuery, useQueryClient } from '@tanstack/react-query';

import { eventPath, guestKeys } from '@/features/events/api';
import { withSession } from '@/features/guests/api';
import { apiRequest } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';

export type Photo = components['schemas']['Photo'];
export type PhotoPage = components['schemas']['CountedPageOf_Photo_'];
type Download = components['schemas']['Download'];
type Feedback = components['schemas']['Feedback'];

const PAGE_SIZE = 100;
// Thumbnail links last for hours; refetching well before that keeps them alive and re-checks access.
const PHOTOS_STALE_MS = 30 * 60_000;

function pageQuery(cursor: string | null): string {
  const query = new URLSearchParams({ limit: String(PAGE_SIZE) });
  if (cursor) query.set('cursor', cursor);
  return query.toString();
}

function usePhotoPages(
  queryKey: readonly (string | boolean)[],
  path: `/${string}`,
  slug: string,
) {
  const client = useQueryClient();
  return useInfiniteQuery({
    queryKey,
    queryFn: ({ pageParam, signal }) =>
      withSession(
        client,
        slug,
        apiRequest<PhotoPage>(`${path}?${pageQuery(pageParam)}`, { signal }),
      ),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    staleTime: PHOTOS_STALE_MS,
  });
}

/*
 * `unlocked` is part of both cache keys: what a session may see changes with it, so pages loaded
 * under one answer are never shown under the other.
 */

/** The photos of one of this session's searches, closest first. */
export function useMatches(slug: string, searchId: string, unlocked: boolean) {
  return usePhotoPages(
    [...guestKeys.matches(slug, searchId), unlocked],
    `${eventPath(slug)}/searches/${encodeURIComponent(searchId)}/photos`,
    slug,
  );
}

/** Every photo the session may browse, oldest first. */
export function useAllPhotos(slug: string, unlocked: boolean) {
  return usePhotoPages(
    [...guestKeys.browse(slug), unlocked],
    `${eventPath(slug)}/photos`,
    slug,
  );
}

export function photosOf(data: InfiniteData<PhotoPage> | undefined): Photo[] {
  return data?.pages.flatMap((page) => page.items) ?? [];
}

/** What the server counted on the newest page it sent: every photo this guest may see. */
export function totalOf(data: InfiniteData<PhotoPage> | undefined): number | undefined {
  return data?.pages.at(-1)?.total;
}

/** Whether the viewer may ask for the next page by itself. A failed one waits for a tap. */
export function canLoadMore(query: {
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  isFetchNextPageError: boolean;
}): boolean {
  return query.hasNextPage && !query.isFetchingNextPage && !query.isFetchNextPageError;
}

export function requestDownload(client: QueryClient, slug: string, photoId: string) {
  return withSession(
    client,
    slug,
    apiRequest<Download>(`${eventPath(slug)}/photos/${encodeURIComponent(photoId)}/download`, {
      method: 'POST',
    }),
  );
}

export function sendFeedback(
  client: QueryClient,
  slug: string,
  searchId: string,
  body: Feedback,
) {
  return withSession(
    client,
    slug,
    apiRequest<void>(`${eventPath(slug)}/searches/${encodeURIComponent(searchId)}/feedback`, {
      method: 'POST',
      json: body,
    }),
  );
}

/** Takes a rejected photo off the screen without loading every page again. */
export function removeMatch(
  client: QueryClient,
  slug: string,
  searchId: string,
  photoId: string,
): void {
  client.setQueriesData<InfiniteData<PhotoPage>>(
    { queryKey: guestKeys.matches(slug, searchId) },
    (data) =>
      data
        ? {
            ...data,
            pages: data.pages.map((page) => ({
              ...page,
              total: Math.max(0, page.total - 1),
              items: page.items.filter((photo) => photo.id !== photoId),
            })),
          }
        : data,
  );
  client.setQueryData<number>(guestKeys.matchCount(slug, searchId), (count) =>
    count === undefined ? count : Math.max(0, count - 1),
  );
}
