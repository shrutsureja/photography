'use client';

import { TriangleAlertIcon } from 'lucide-react';
import { useState } from 'react';

import { DownloadAll, type DownloadAllState } from '@/components/photo/download-all';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Spinner } from '@/components/ui/spinner';
import { InAppHint } from '@/features/events/in-app-hint';
import { type Quality, useZipDownload, type ZipState } from '@/features/downloads/use-zip-download';
import { ApiError, isApiError } from '@/lib/api/client';

export function toDownloadAllState(download: ZipState | null | undefined): DownloadAllState {
  if (!download) return { status: 'idle' };
  switch (download.status) {
    case 'queued':
      return { status: 'queued', place: download.queue_position ?? 1 };
    case 'building':
      return { status: 'building', percent: download.percent };
    case 'ready':
      return {
        status: 'ready',
        parts: download.parts.map((part) => ({
          id: String(part.part),
          bytes: part.bytes,
          photoCount: part.photo_count,
        })),
      };
    case 'failed':
    case 'expired':
      return { status: download.status };
  }
}

function startProblem(error: unknown): string {
  if (isApiError(error, 422, 'download_too_large')) {
    return 'The originals are more than 5 GB together. Choose phone size.';
  }
  if (isApiError(error, 422, 'nothing_to_download')) return 'There are no photos to put in a ZIP.';
  if (isApiError(error, 404)) return 'Your photos have changed. Take a new selfie and try again.';
  return error instanceof ApiError ? error.message : 'Try again.';
}

function buttonLabel(download: ZipState | null | undefined, count: number | undefined): string {
  if (download?.status === 'ready') return 'Your ZIP is ready';
  if (download?.status === 'queued' || download?.status === 'building') return 'Making your ZIP';
  return count === undefined ? 'Download all' : `Download all ${count}`;
}

/** The "Download all" button of "My photos" and the sheet behind it. */
export function DownloadAllDialog({
  slug,
  searchId,
  count,
}: {
  slug: string;
  searchId: string;
  /** Unknown until every page of an old search has loaded. */
  count: number | undefined;
}) {
  const zip = useZipDownload(slug, searchId);
  const [size, setSize] = useState<Quality>('phone');

  return (
    <Dialog>
      <DialogTrigger render={<Button size="lg" className="flex-1" />}>
        {zip.download?.status === 'queued' || zip.download?.status === 'building' ? (
          <Spinner data-icon="inline-start" />
        ) : null}
        {buttonLabel(zip.download, count)}
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Download all</DialogTitle>
        </DialogHeader>
        <InAppHint />
        {zip.startError ? (
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden="true" />
            <AlertTitle>The ZIP was not started</AlertTitle>
            <AlertDescription>{startProblem(zip.startError)}</AlertDescription>
          </Alert>
        ) : null}
        {zip.isChecking ? (
          <p role="status" className="flex items-center gap-3">
            <Spinner className="size-6" /> Checking your ZIP
          </p>
        ) : zip.checkFailed ? (
          <>
            <p role="alert">We could not check on your ZIP.</p>
            <Button size="lg" onClick={zip.check}>
              Try again
            </Button>
          </>
        ) : (
          <DownloadAll
            state={toDownloadAllState(zip.download)}
            photoCount={count}
            size={size}
            onSizeChange={setSize}
            onStart={() => zip.start(size)}
            onDownloadPart={(part) => zip.downloadPart(Number(part))}
            isStarting={zip.isStarting}
            busyPartId={zip.busyPart === null ? null : String(zip.busyPart)}
            onReset={zip.reset}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
