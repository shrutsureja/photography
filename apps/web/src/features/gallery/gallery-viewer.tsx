'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import dynamic from 'next/dynamic';
import { useCallback, useEffect, useRef } from 'react';
import { toast } from 'sonner';

import type { GalleryPhoto } from '@/components/photo/types';
import { track } from '@/features/analytics/track';
import { guestKeys } from '@/features/events/api';
import { removeMatch, requestDownload, sendFeedback } from '@/features/gallery/api';
import type { useOpenPhoto } from '@/features/gallery/use-open-photo';
import { isApiError } from '@/lib/api/client';
import { startDownload } from '@/lib/start-download';

// Loaded when the first photo is opened, not with the grid.
const PhotoViewer = dynamic(
  () => import('@/components/photo/photo-viewer').then((module) => module.PhotoViewer),
  { ssr: false },
);

/** How close to the end of the loaded photos the next page is asked for. */
const PREFETCH_DISTANCE = 5;

export function GalleryViewer({
  slug,
  photos,
  viewer,
  total,
  searchId,
  hasMore,
  loadMore,
}: {
  slug: string;
  photos: readonly GalleryPhoto[];
  viewer: ReturnType<typeof useOpenPhoto>;
  total?: number;
  /** Set on "My photos", where a photo can be rejected. */
  searchId?: string;
  hasMore: boolean;
  loadMore: () => void;
}) {
  const client = useQueryClient();
  const { openId, show, close } = viewer;
  const found = photos.findIndex((photo) => photo.id === openId);
  const index = found < 0 ? null : found;
  const scope = searchId ? 'own' : 'all';

  const viewed = useRef(new Set<string>());
  const currentId = index === null ? null : openId;
  useEffect(() => {
    // Counted once per photo, however often it is swiped past.
    if (!currentId || viewed.current.has(currentId)) return;
    viewed.current.add(currentId);
    track(slug, { name: 'photo_viewed', properties: { scope } });
  }, [currentId, slug, scope]);

  const nearEnd = index !== null && hasMore && index >= photos.length - PREFETCH_DISTANCE;
  // A reloaded page can name a photo from a later page: keep loading until it turns up.
  const seeking = openId !== null && index === null && hasMore;
  const wantsMore = nearEnd || seeking;
  useEffect(() => {
    if (wantsMore) loadMore();
  }, [wantsMore, loadMore]);

  const download = useMutation({
    mutationFn: (photo: GalleryPhoto) => requestDownload(client, slug, photo.id),
    onSuccess: ({ url }) => {
      startDownload(url);
      toast.success('Download started. Look in your Downloads or gallery.');
    },
    onError: (error) => {
      // An ended session has its own screen, which is already on its way.
      if (isApiError(error, 401)) return;
      if (isApiError(error, 404)) {
        toast.error('That photo is no longer available.');
        void client.invalidateQueries({ queryKey: guestKeys.photos(slug) });
        void client.invalidateQueries({ queryKey: guestKeys.session(slug) });
        return;
      }
      toast.error('The download did not start. Check your connection and try again.');
    },
  });

  const reject = useMutation({
    mutationFn: (photoId: string) =>
      sendFeedback(client, slug, searchId ?? '', { verdict: 'not_me', photo_id: photoId }),
    onSuccess: (_, photoId) => {
      const at = photos.findIndex((photo) => photo.id === photoId);
      const neighbour = photos[at + 1] ?? photos[at - 1];
      if (neighbour) show(neighbour.id);
      else close();
      if (searchId) removeMatch(client, slug, searchId, photoId);
      toast.success('Removed from your photos.');
    },
    onError: (error) => {
      if (!isApiError(error, 401)) toast.error('That did not go through. Try again.');
    },
  });

  const changeIndex = useCallback(
    (next: number) => {
      const photo = photos[next];
      if (photo && photo.id !== openId) show(photo.id);
    },
    [photos, openId, show],
  );

  if (index === null) return null;
  return (
    <PhotoViewer
      photos={photos}
      index={index}
      total={total}
      onIndexChange={changeIndex}
      onClose={close}
      isDownloading={download.isPending}
      onDownload={(photo) => download.mutate(photo)}
      onNotMe={searchId ? (photo) => reject.mutate(photo.id) : undefined}
    />
  );
}
