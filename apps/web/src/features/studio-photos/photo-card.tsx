'use client';

import { ImageIcon, RotateCcwIcon, Trash2Icon } from 'lucide-react';

import { PhotoStatusBadge } from '@/components/studio/status-badges';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { formatBytes, plural } from '@/features/studio-api/format';
import type { StudioPhoto } from '@/features/studio-api/types';
import { failureText, needsUpload } from '@/features/studio-photos/errors';

export function PhotoCard({
  photo,
  retrying,
  onOpen,
  onRetry,
  onDelete,
}: {
  photo: StudioPhoto;
  retrying: boolean;
  /** Called only for photos with a preview. */
  onOpen: () => void;
  onRetry: () => void;
  onDelete: () => void;
}) {
  const failed = photo.status === 'failed';
  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-surface border bg-card p-2">
      <div className="flex aspect-square items-center justify-center overflow-hidden rounded-tile bg-muted">
        {photo.thumb_url && photo.preview_url ? (
          <button
            type="button"
            onClick={onOpen}
            className="flex size-full items-center justify-center"
            aria-label={`Open ${photo.filename}`}
          >
            {/* Contained, never cropped. A plain img: presigned URLs skip the Next optimizer. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={photo.thumb_url}
              alt=""
              loading="lazy"
              decoding="async"
              className="max-h-full max-w-full object-contain"
            />
          </button>
        ) : (
          <ImageIcon aria-hidden="true" className="size-8 text-muted-foreground" />
        )}
      </div>
      <p className="truncate text-sm font-semibold" title={photo.filename}>
        {photo.filename}
      </p>
      <div className="flex flex-wrap items-center justify-between gap-1">
        <PhotoStatusBadge status={photo.status} />
        <span className="text-sm text-muted-foreground">
          {photo.face_count === null ? formatBytes(photo.bytes_original) : plural(photo.face_count, 'face')}
        </span>
      </div>
      {failed ? <p className="text-sm text-destructive">{failureText(photo.error)}</p> : null}
      <div className="mt-auto flex items-center justify-end gap-1">
        {failed && !needsUpload(photo.error) ? (
          <Button variant="outline" size="sm" className="mr-auto" disabled={retrying} onClick={onRetry}>
            {retrying ? (
              <Spinner data-icon="inline-start" />
            ) : (
              <RotateCcwIcon aria-hidden="true" data-icon="inline-start" />
            )}
            Retry
          </Button>
        ) : null}
        <Button variant="ghost" size="icon-sm" aria-label={`Delete ${photo.filename}`} onClick={onDelete}>
          <Trash2Icon aria-hidden="true" />
        </Button>
      </div>
    </li>
  );
}
