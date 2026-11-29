'use client';

import { skipToken, useQuery } from '@tanstack/react-query';
import { CameraIcon, SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import { useCallback } from 'react';

import { PhotoGrid } from '@/components/photo/photo-grid';
import { buttonVariants } from '@/components/ui/button';
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty';
import { DownloadAllDialog } from '@/features/downloads/download-all-dialog';
import { guestKeys } from '@/features/events/api';
import { useGuestEvent } from '@/features/events/event-context';
import { canLoadMore, photosOf, useMatches } from '@/features/gallery/api';
import { canBrowse, GalleryLayout } from '@/features/gallery/gallery-layout';
import { GalleryViewer } from '@/features/gallery/gallery-viewer';
import { MissingPhotosDialog } from '@/features/gallery/missing-photos-dialog';
import { useOpenPhoto } from '@/features/gallery/use-open-photo';
import type { GuestSession } from '@/features/guests/api';
import { guestRoutes } from '@/features/guests/routes';

function headingFor(count: number): string {
  return `${count} ${count === 1 ? 'photo' : 'photos'} of you`;
}

/** Before the first search, or after the guest erased it. */
function NoSearchYet({ session }: { session: GuestSession }) {
  const { slug } = useGuestEvent();
  const routes = guestRoutes(slug);
  return (
    <GalleryLayout session={session} tab="mine" heading="Your photos">
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <CameraIcon aria-hidden="true" />
          </EmptyMedia>
          <EmptyTitle>Find the photos you are in</EmptyTitle>
          <EmptyDescription>
            {session.consented
              ? 'Take one selfie and we show every photo with you in it.'
              : 'To search by face you first need to agree to face matching.'}
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent>
          <Link
            href={session.consented ? routes.selfie : routes.enter()}
            className={buttonVariants({ size: 'lg', className: 'w-full' })}
          >
            {session.consented ? 'Take a selfie' : 'Agree and search'}
          </Link>
        </EmptyContent>
      </Empty>
    </GalleryLayout>
  );
}

function Matches({ session, searchId }: { session: GuestSession; searchId: string }) {
  const { slug, event } = useGuestEvent();
  const routes = guestRoutes(slug);
  const query = useMatches(slug, searchId, session.unlocked);
  const { fetchNextPage } = query;
  const loadMore = useCallback(
    () => void fetchNextPage({ cancelRefetch: false }),
    [fetchNextPage],
  );
  const viewer = useOpenPhoto();
  // Written by the search itself. After a reload it is unknown until every page is in.
  const { data: searched } = useQuery<number>({
    queryKey: guestKeys.matchCount(slug, searchId),
    queryFn: skipToken,
  });
  const photos = photosOf(query.data);
  const complete = query.isSuccess && !query.hasNextPage;
  const count = complete ? photos.length : searched;
  const empty = complete && photos.length === 0;
  const status = query.data ? 'ready' : query.isError ? 'error' : 'loading';

  return (
    <GalleryLayout
      session={session}
      tab="mine"
      heading={
        count !== undefined && !empty
          ? headingFor(count)
          : status === 'loading'
            ? null
            : 'Your photos'
      }
      links={<MissingPhotosDialog slug={slug} searchId={searchId} />}
      actions={
        empty ? (
          <Link href={routes.selfie} className={buttonVariants({ size: 'lg', className: 'flex-1' })}>
            Take another selfie
          </Link>
        ) : status === 'ready' ? (
          <>
            <DownloadAllDialog slug={slug} searchId={searchId} count={count} />
            <Link href={routes.selfie} className={buttonVariants({ variant: 'outline', size: 'lg' })}>
              Retake
            </Link>
          </>
        ) : null
      }
    >
      {empty ? (
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <SearchXIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>No photos of you yet</EmptyTitle>
            <EmptyDescription>
              Try a clearer selfie, facing the light. Photos still being processed can appear later.
            </EmptyDescription>
          </EmptyHeader>
          {canBrowse(event.browse_public, session) ? (
            <EmptyContent>
              <Link href={routes.photos('all')} className={buttonVariants({ variant: 'outline' })}>
                Browse all photos
              </Link>
            </EmptyContent>
          ) : null}
        </Empty>
      ) : (
        <PhotoGrid
          photos={photos}
          status={status}
          onOpen={(index) => {
            const photo = photos[index];
            if (photo) viewer.open(photo.id);
          }}
          onRetry={() => void query.refetch()}
          emptyTitle="No photos of you yet"
          emptyDescription="Try another selfie."
          hasMore={query.hasNextPage}
          isLoadingMore={query.isFetchingNextPage}
          loadFailed={query.isFetchNextPageError}
          onLoadMore={loadMore}
        />
      )}
      <GalleryViewer
        slug={slug}
        photos={photos}
        viewer={viewer}
        total={count}
        searchId={searchId}
        hasMore={canLoadMore(query)}
        loadMore={loadMore}
      />
    </GalleryLayout>
  );
}

export function MyPhotos({ session }: { session: GuestSession }) {
  const searchId = session.last_search_id;
  if (!searchId) return <NoSearchYet session={session} />;
  // Keyed, so a new search starts with its own pages and ZIP.
  return <Matches key={searchId} session={session} searchId={searchId} />;
}
