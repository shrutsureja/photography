'use client';

import { ImagesIcon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/studio/confirm-dialog';
import { NativeSelect } from '@/components/studio/native-select';
import { PageBody, PageHeader } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { PHOTO_STATUS_LOOK } from '@/components/studio/status-badges';
import { Button, buttonVariants } from '@/components/ui/button';
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty';
import { Field, FieldLabel } from '@/components/ui/field';
import { Spinner } from '@/components/ui/spinner';
import { errorText } from '@/features/studio-api/errors';
import type { PhotoFilter } from '@/features/studio-api/keys';
import type { PhotoStatus, StudioPhoto } from '@/features/studio-api/types';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { useFolders } from '@/features/studio-events/queries';
import { useOpenPhoto } from '@/features/gallery/use-open-photo';
import { PhotoCard } from '@/features/studio-photos/photo-card';
import { ProgressCard } from '@/features/studio-photos/progress-card';
import { StudioViewer } from '@/features/studio-photos/studio-viewer';
import { useDeletePhoto, usePhotos, useRetryPhoto } from '@/features/studio-photos/queries';

function isPhotoStatus(value: string | null): value is PhotoStatus {
  return value !== null && Object.hasOwn(PHOTO_STATUS_LOOK, value);
}

export function PhotosScreen() {
  const event = useCurrentEvent();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const status = params.get('status');
  const filter: PhotoFilter = {
    folderId: params.get('folder'),
    status: isPhotoStatus(status) ? status : null,
  };
  const folders = useFolders(event.id);
  const photos = usePhotos(event.id, filter);
  const retry = useRetryPhoto(event.id);
  const remove = useDeletePhoto(event.id);
  const [deleting, setDeleting] = useState<StudioPhoto | null>(null);
  const items = photos.data?.pages.flatMap((page) => page.items) ?? [];
  const viewer = useOpenPhoto();
  const { fetchNextPage } = photos;
  const loadMore = useCallback(() => void fetchNextPage(), [fetchNextPage]);
  const filtered = filter.folderId !== null || filter.status !== null;

  // The filter lives in the URL, so reload and back keep it.
  function setFilter(name: 'folder' | 'status', value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    router.replace(next.size > 0 ? `${pathname}?${next}` : pathname, { scroll: false });
  }

  const uploadHref = `/studio/events/${event.id}/upload${
    filter.folderId ? `?folder=${filter.folderId}` : ''
  }`;

  return (
    <PageBody
      action={
        <Link href={uploadHref} className={buttonVariants({ size: 'lg' })}>
          <UploadIcon aria-hidden="true" data-icon="inline-start" />
          Upload photos
        </Link>
      }
    >
      <PageHeader title="Photos" description={event.name} />
      <ProgressCard eventId={event.id} />
      <div className="grid gap-3 sm:grid-cols-2 lg:max-w-2xl">
        <Field>
          <FieldLabel htmlFor="photo-folder">Folder</FieldLabel>
          <NativeSelect
            id="photo-folder"
            value={filter.folderId ?? ''}
            onChange={(change) => setFilter('folder', change.target.value)}
          >
            <option value="">All folders</option>
            {folders.data?.map((folder) => (
              <option key={folder.id} value={folder.id}>
                {folder.name}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field>
          <FieldLabel htmlFor="photo-status">Status</FieldLabel>
          <NativeSelect
            id="photo-status"
            value={filter.status ?? ''}
            onChange={(change) => setFilter('status', change.target.value)}
          >
            <option value="">All statuses</option>
            {Object.entries(PHOTO_STATUS_LOOK).map(([value, look]) => (
              <option key={value} value={value}>
                {look.label}
              </option>
            ))}
          </NativeSelect>
        </Field>
      </div>
      {photos.isPending ? <LoadingState label="Loading photos" /> : null}
      {photos.isError && items.length === 0 ? (
        <ErrorState error={photos.error} onRetry={() => void photos.refetch()} />
      ) : null}
      {photos.isSuccess && items.length === 0 ? (
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <ImagesIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>{filtered ? 'Nothing matches' : 'No photos yet'}</EmptyTitle>
            <EmptyDescription>
              {filtered ? 'Try another folder or status.' : 'Upload the first photos to see them here.'}
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : null}
      {items.length > 0 ? (
        <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
          {items.map((photo) => (
            <PhotoCard
              key={photo.id}
              photo={photo}
              retrying={retry.isPending && retry.variables === photo.id}
              onRetry={() =>
                retry.mutate(photo.id, { onError: (error) => toast.error(errorText(error)) })
              }
              onOpen={() => viewer.open(photo.id)}
              onDelete={() => setDeleting(photo)}
            />
          ))}
        </ul>
      ) : null}
      {photos.hasNextPage ? (
        <Button
          variant="outline"
          className="self-center"
          disabled={photos.isFetchingNextPage}
          onClick={() => void photos.fetchNextPage()}
        >
          {photos.isFetchingNextPage ? <Spinner data-icon="inline-start" /> : null}
          Show more photos
        </Button>
      ) : null}
      <StudioViewer
        items={items}
        viewer={viewer}
        hasMore={photos.hasNextPage && !photos.isFetchingNextPage}
        loadMore={loadMore}
      />
      <ConfirmDialog
        open={deleting !== null}
        title="Delete this photo?"
        description={`${deleting?.filename ?? ''} is removed for you and for guests. This cannot be undone.`}
        confirmLabel="Delete photo"
        destructive
        pending={remove.isPending}
        onConfirm={() => {
          if (!deleting) return;
          remove.mutate(deleting.id, {
            onError: (error) => toast.error(errorText(error)),
            onSettled: () => setDeleting(null),
          });
        }}
        onClose={() => setDeleting(null)}
      />
    </PageBody>
  );
}
