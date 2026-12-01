'use client';

import dynamic from 'next/dynamic';
import { useEffect } from 'react';

import type { GalleryPhoto } from '@/components/photo/types';
import type { StudioPhoto } from '@/features/studio-api/types';
import type { useOpenPhoto } from '@/features/gallery/use-open-photo';

// Loaded when the first photo is opened, not with the list.
const PhotoViewer = dynamic(
  () => import('@/components/photo/photo-viewer').then((module) => module.PhotoViewer),
  { ssr: false },
);

/** How close to the end of the loaded photos the next page is asked for. */
const PREFETCH_DISTANCE = 5;

/** Photos still processing or failed have no URLs or size; the viewer skips them. */
export function viewablePhotos(items: readonly StudioPhoto[]): GalleryPhoto[] {
  return items.flatMap(({ id, width, height, thumb_url, preview_url }) =>
    width !== null && height !== null && thumb_url !== null && preview_url !== null
      ? [{ id, width, height, thumb_url, preview_url }]
      : [],
  );
}

export function StudioViewer({
  items,
  viewer,
  hasMore,
  loadMore,
}: {
  items: readonly StudioPhoto[];
  viewer: ReturnType<typeof useOpenPhoto>;
  /** False while a page is loading, so the next one is not asked for twice. */
  hasMore: boolean;
  loadMore: () => void;
}) {
  const { openId, show, close } = viewer;
  const photos = viewablePhotos(items);
  const found = photos.findIndex((photo) => photo.id === openId);
  const index = found < 0 ? null : found;

  const nearEnd = index !== null && hasMore && index >= photos.length - PREFETCH_DISTANCE;
  // A reloaded page can name a photo from a later page: keep loading until it turns up.
  const seeking = openId !== null && index === null && hasMore;
  const wantsMore = nearEnd || seeking;
  useEffect(() => {
    if (wantsMore) loadMore();
  }, [wantsMore, loadMore, photos.length]);

  function changeIndex(next: number): void {
    const photo = photos[next];
    if (photo && photo.id !== openId) show(photo.id);
  }

  if (index === null) return null;
  return <PhotoViewer photos={photos} index={index} onIndexChange={changeIndex} onClose={close} />;
}
