'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { toast } from 'sonner';

import { eventPath, guestKeys } from '@/features/events/api';
import { withSession, zipStorageKey } from '@/features/guests/api';
import { apiRequest, isApiError } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';
import { readStored, writeStored } from '@/lib/browser-storage';
import { startDownload } from '@/lib/start-download';

type ZipDownload = components['schemas']['ZipDownload'];
export type Quality = components['schemas']['Quality'];
/** What is kept in memory: the part links are signed again when a part is tapped. */
export type ZipState = Omit<ZipDownload, 'parts'> & {
  parts: Omit<ZipDownload['parts'][number], 'url'>[];
};

const FIRST_POLL_MS = 1500;
const SLOWEST_POLL_MS = 10_000;
const POLL_GROWTH = 1.5;

/** Quick while a small ZIP may be seconds away, then backing off. */
export function pollDelay(polls: number): number {
  return Math.min(SLOWEST_POLL_MS, FIRST_POLL_MS * POLL_GROWTH ** Math.max(0, polls - 1));
}

function withoutLinks({ parts, ...download }: ZipDownload): ZipState {
  return {
    ...download,
    parts: parts.map(({ part, bytes, photo_count }) => ({ part, bytes, photo_count })),
  };
}

/** The ZIP asked for earlier, if it was for this search. */
function storedDownload(slug: string, searchId: string): string | null {
  const [forSearch, id] = readStored(zipStorageKey(slug))?.split(' ') ?? [];
  return forSearch === searchId && id ? id : null;
}

export function useZipDownload(slug: string, searchId: string) {
  const client = useQueryClient();
  const [id, setId] = useState(() => storedDownload(slug, searchId));

  function remember(next: string | null): void {
    writeStored(zipStorageKey(slug), next ? `${searchId} ${next}` : null);
    setId(next);
  }

  const get = (downloadId: string, signal?: AbortSignal) =>
    withSession(
      client,
      slug,
      apiRequest<ZipDownload>(`${eventPath(slug)}/downloads/${encodeURIComponent(downloadId)}`, {
        signal,
      }),
    );

  const query = useQuery({
    queryKey: guestKeys.zip(slug, id ?? 'none'),
    queryFn: async ({ signal }): Promise<ZipState | null> => {
      try {
        return withoutLinks(await get(id ?? '', signal));
      } catch (error) {
        if (!isApiError(error, 404)) throw error;
        // Erased, or made by an earlier session of this browser.
        writeStored(zipStorageKey(slug), null);
        return null;
      }
    },
    enabled: id !== null,
    // Pauses by itself while the page is hidden, and asks again when it is back.
    refetchInterval: ({ state }) =>
      state.data?.status === 'queued' || state.data?.status === 'building'
        ? pollDelay(state.dataUpdateCount + state.errorUpdateCount)
        : false,
    staleTime: 0,
  });

  const start = useMutation({
    mutationFn: (quality: Quality) =>
      withSession(
        client,
        slug,
        apiRequest<ZipDownload>(`${eventPath(slug)}/downloads`, {
          method: 'POST',
          json: { quality, scope: 'matches', search_id: searchId },
        }),
      ),
    onSuccess: (download) => {
      client.setQueryData(guestKeys.zip(slug, download.id), withoutLinks(download));
      remember(download.id);
    },
    onError: (error) => {
      if (!isApiError(error, 409, 'download_in_progress')) return;
      const active = error.details.id;
      if (typeof active !== 'string') return;
      remember(active);
      toast.info('One ZIP at a time. This is the one already being made.');
    },
  });

  const part = useMutation({
    mutationFn: async (number: number) => {
      // Signed now: a link lasts 15 minutes.
      const fresh = await get(id ?? '');
      client.setQueryData(guestKeys.zip(slug, fresh.id), withoutLinks(fresh));
      return fresh.parts.find((item) => item.part === number)?.url ?? null;
    },
    onSuccess: (url) => {
      if (url) startDownload(url);
    },
    onError: (error) => {
      // An ended session has its own screen, which is already on its way.
      if (isApiError(error, 401)) return;
      toast.error('The download did not start. Check your connection and try again.');
    },
  });

  return {
    download: id === null ? null : query.data,
    isChecking: id !== null && query.isPending,
    checkFailed: id !== null && query.isError && !query.data,
    check: () => void query.refetch(),
    start: (quality: Quality) => start.mutate(quality),
    isStarting: start.isPending,
    startError: isApiError(start.error, 409, 'download_in_progress') ? null : start.error,
    downloadPart: (number: number) => part.mutate(number),
    busyPart: part.isPending ? part.variables : null,
    reset: () => remember(null),
  };
}
