import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { type PhotoFilter, studioKeys } from '@/features/studio-api/keys';
import type { Page, Progress, StudioPhoto } from '@/features/studio-api/types';
import { refreshEvent } from '@/features/studio-events/queries';
import { needsUpload } from '@/features/studio-photos/errors';
import { ApiError, apiRequest } from '@/lib/api/client';

const PHOTO_PAGE_SIZE = 60;
const MAX_PAGE_SIZE = 200;
const RETRY_CONCURRENCY = 4;
const PROGRESS_POLL_MS = 3000;

export function isProcessing(progress: Progress): boolean {
  return progress.counts.uploaded + progress.counts.processing > 0;
}

/**
 * Polls while photos wait or process, and refreshes counts and lists as they finish.
 * `live` keeps polling while this browser is still uploading.
 */
export function useProgress(eventId: string, live = false) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: studioKeys.progress(eventId),
    queryFn: ({ signal }) => apiRequest<Progress>(`/events/${eventId}/progress`, { signal }),
    refetchInterval: ({ state }) =>
      live || (state.data && isProcessing(state.data)) ? PROGRESS_POLL_MS : false,
    staleTime: 0,
  });

  const counts = query.data?.counts;
  const settled = counts ? `${counts.ready}/${counts.failed}` : null;
  const previous = useRef(settled);
  useEffect(() => {
    if (previous.current !== null && previous.current !== settled) {
      void queryClient.invalidateQueries({ queryKey: studioKeys.allPhotos(eventId) });
      void queryClient.invalidateQueries({ queryKey: studioKeys.folders(eventId) });
      void queryClient.invalidateQueries({ queryKey: studioKeys.events });
    }
    previous.current = settled;
  }, [settled, eventId, queryClient]);

  return query;
}

function photosPath(eventId: string, filter: PhotoFilter, cursor: string | null, limit: number) {
  const query = new URLSearchParams({ limit: String(limit) });
  if (filter.folderId) query.set('folder_id', filter.folderId);
  if (filter.status) query.set('status', filter.status);
  if (cursor) query.set('cursor', cursor);
  return `/events/${eventId}/photos?${query}` as const;
}

export function usePhotos(eventId: string, filter: PhotoFilter) {
  return useInfiniteQuery({
    queryKey: studioKeys.photos(eventId, filter),
    queryFn: ({ pageParam, signal }) =>
      apiRequest<Page<StudioPhoto>>(photosPath(eventId, filter, pageParam, PHOTO_PAGE_SIZE), {
        signal,
      }),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
  });
}

export function useRetryPhoto(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (photoId: string) =>
      apiRequest<StudioPhoto>(`/photos/${photoId}/retry`, { method: 'POST' }),
    onSettled: () => refreshEvent(queryClient, eventId),
  });
}

export function useDeletePhoto(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (photoId: string) => apiRequest<void>(`/photos/${photoId}`, { method: 'DELETE' }),
    onSettled: () => refreshEvent(queryClient, eventId),
  });
}

export interface RetryOutcome {
  retried: number;
  /** Photos whose file has to be chosen and uploaded again. */
  needUpload: number;
  errors: number;
}

async function listFailed(eventId: string, folderId: string | null): Promise<StudioPhoto[]> {
  const filter: PhotoFilter = { folderId, status: 'failed' };
  const photos: StudioPhoto[] = [];
  let cursor: string | null = null;
  do {
    const page: Page<StudioPhoto> = await apiRequest<Page<StudioPhoto>>(
      photosPath(eventId, filter, cursor, MAX_PAGE_SIZE),
    );
    photos.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return photos;
}

export function useRetryFailed(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (folderId: string | null): Promise<RetryOutcome> => {
      const failed = await listFailed(eventId, folderId);
      const retryable = failed.filter((photo) => !needsUpload(photo.error));
      const outcome: RetryOutcome = {
        retried: 0,
        needUpload: failed.length - retryable.length,
        errors: 0,
      };
      const queue = retryable.values();
      const work = async () => {
        for (const photo of queue) {
          try {
            await apiRequest(`/photos/${photo.id}/retry`, { method: 'POST' });
            outcome.retried += 1;
          } catch (error) {
            if (!(error instanceof ApiError)) throw error;
            // Counted and reported: one photo must not stop the others.
            outcome.errors += 1;
          }
        }
      };
      await Promise.all(Array.from({ length: RETRY_CONCURRENCY }, work));
      return outcome;
    },
    onSettled: () => refreshEvent(queryClient, eventId),
  });
}
