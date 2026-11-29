'use client';

import Link from 'next/link';

import { ErrorState, LoadingState } from '@/components/studio/states';
import { Card, CardContent } from '@/components/ui/card';
import { Progress, ProgressLabel } from '@/components/ui/progress';
import { formatCount, formatSeconds, plural } from '@/features/studio-api/format';
import { isProcessing, useProgress } from '@/features/studio-photos/queries';
import { RetryFailedButton } from '@/features/studio-photos/retry-failed-button';
import { isUnfinished, useUpload } from '@/features/studio-upload/upload-provider';

/** How far the server is with what it has accepted. Hidden until there is a photo. */
export function ProgressCard({ eventId }: { eventId: string }) {
  const { snapshot } = useUpload();
  // While this browser is uploading into the event, new photos keep arriving.
  const live = snapshot?.eventId === eventId && isUnfinished(snapshot);
  const progress = useProgress(eventId, live);

  if (progress.isPending) return <LoadingState label="Loading progress" />;
  if (!progress.data) {
    return <ErrorState error={progress.error} onRetry={() => void progress.refetch()} />;
  }

  const { counts, oldest_pending_seconds: oldest } = progress.data;
  const accepted = counts.uploaded + counts.processing + counts.ready + counts.failed;
  const waiting = counts.uploaded + counts.processing;
  if (accepted + counts.pending_upload === 0) return null;

  return (
    <Card>
      <CardContent className="flex flex-col gap-3">
        <Progress value={accepted === 0 ? 0 : (counts.ready / accepted) * 100}>
          <ProgressLabel>
            {formatCount(counts.ready)} of {formatCount(accepted)} ready
          </ProgressLabel>
        </Progress>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-muted-foreground" aria-live="polite">
            {formatCount(waiting)} processing · {formatCount(counts.failed)} failed
            {isProcessing(progress.data) && oldest !== null
              ? ` · oldest waiting ${formatSeconds(oldest)}`
              : ''}
          </p>
          <div className="flex flex-wrap gap-2">
            {counts.failed > 0 ? (
              <>
                <Link
                  href={`/studio/events/${eventId}/photos?status=failed`}
                  className="inline-flex min-h-control-sm items-center font-semibold text-primary underline underline-offset-4"
                >
                  See failed
                </Link>
                <RetryFailedButton eventId={eventId} />
              </>
            ) : null}
          </div>
        </div>
        {counts.pending_upload > 0 && !live ? (
          <p className="text-muted-foreground">
            {plural(counts.pending_upload, 'file')} started uploading but did not finish.{' '}
            <Link
              href={`/studio/events/${eventId}/upload`}
              className="font-semibold text-primary underline underline-offset-4"
            >
              Choose the same files again to continue.
            </Link>
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
