'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect } from 'react';

import { PhotoGrid } from '@/components/photo/photo-grid';
import { Button } from '@/components/ui/button';
import { guestKeys } from '@/features/events/api';
import { useGuestEvent } from '@/features/events/event-context';
import { canLoadMore, photosOf, useAllPhotos } from '@/features/gallery/api';
import { GalleryLayout } from '@/features/gallery/gallery-layout';
import { GalleryViewer } from '@/features/gallery/gallery-viewer';
import { useOpenPhoto } from '@/features/gallery/use-open-photo';
import type { GuestSession } from '@/features/guests/api';
import { isApiError } from '@/lib/api/client';
import { formatPhotoCount } from '@/lib/format';

export function AllPhotos({ session }: { session: GuestSession }) {
  const { slug, event } = useGuestEvent();
  const client = useQueryClient();
  const query = useAllPhotos(slug, session.unlocked);
  const viewer = useOpenPhoto();
  const photos = photosOf(query.data);
  const status = query.data ? 'ready' : query.isError ? 'error' : 'loading';

  // 404 means browsing is no longer allowed: ask again what this guest may do.
  const refused = isApiError(query.error, 404);
  useEffect(() => {
    if (!refused) return;
    void client.invalidateQueries({ queryKey: guestKeys.event(slug) });
    void client.invalidateQueries({ queryKey: guestKeys.session(slug) });
  }, [refused, client, slug]);

  const { fetchNextPage } = query;
  const loadMore = useCallback(
    () => void fetchNextPage({ cancelRefetch: false }),
    [fetchNextPage],
  );

  // The public count leaves private photos out, so it is only right before unlocking.
  const heading =
    session.unlocked || event.photo_count === 0 ? 'All photos' : formatPhotoCount(event.photo_count);

  return (
    <GalleryLayout session={session} tab="all" heading={heading}>
      <PhotoGrid
        photos={photos}
        status={status}
        onOpen={(index) => {
          const photo = photos[index];
          if (photo) viewer.open(photo.id);
        }}
        onRetry={() => void query.refetch()}
        emptyTitle="Photos are on the way"
        emptyDescription="The photographer has not added photos yet. Check back soon."
        emptyAction={
          <Button disabled={query.isFetching} onClick={() => void query.refetch()}>
            Check again
          </Button>
        }
        hasMore={query.hasNextPage}
        isLoadingMore={query.isFetchingNextPage}
        loadFailed={query.isFetchNextPageError}
        onLoadMore={loadMore}
      />
      <GalleryViewer
        slug={slug}
        photos={photos}
        viewer={viewer}
        total={session.unlocked ? undefined : event.photo_count}
        hasMore={canLoadMore(query)}
        loadMore={loadMore}
      />
    </GalleryLayout>
  );
}
