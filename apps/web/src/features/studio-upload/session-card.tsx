'use client';

import { CircleCheckIcon, PauseCircleIcon, TriangleAlertIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/studio/confirm-dialog';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Progress, ProgressLabel } from '@/components/ui/progress';
import { formatBytes, formatCount, formatSeconds, plural } from '@/features/studio-api/format';
import type { ItemView, UploadSnapshot } from '@/features/studio-upload/session';
import { isUnfinished } from '@/features/studio-upload/upload-provider';

const ROW_LABELS: Partial<Record<ItemView['status'], string>> = {
  done: 'Uploaded',
  duplicate: 'Already there',
};

function sentCount({ counts }: UploadSnapshot): number {
  return counts.done + counts.duplicate + counts.confirming;
}

function headline(snapshot: UploadSnapshot): string {
  const total = formatCount(snapshot.total);
  if (snapshot.phase === 'paused') return `Paused at ${formatCount(sentCount(snapshot))} of ${total}`;
  if (snapshot.phase === 'finished') {
    return snapshot.counts.failed > 0
      ? `Finished with ${plural(snapshot.counts.failed, 'failed file')}`
      : 'All files are uploaded';
  }
  if (sentCount(snapshot) === 0 && snapshot.active.length === 0) {
    return `Checking files: ${formatCount(snapshot.checked)} of ${total}`;
  }
  return `Uploading ${formatCount(sentCount(snapshot))} of ${total}`;
}

function Counts({ snapshot }: { snapshot: UploadSnapshot }) {
  const { counts } = snapshot;
  return (
    <p className="text-muted-foreground">
      {formatCount(counts.done)} uploaded · {formatCount(counts.duplicate)} already there ·{' '}
      {formatCount(counts.failed)} failed
    </p>
  );
}

export function SessionCard({
  snapshot,
  onDiscard,
}: {
  snapshot: UploadSnapshot;
  onDiscard: () => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const unfinished = isUnfinished(snapshot);
  const percent = snapshot.totalBytes === 0 ? 0 : (snapshot.sentBytes / snapshot.totalBytes) * 100;

  return (
    <Card>
      <CardContent className="flex flex-col gap-3">
        {snapshot.message ? (
          <Alert variant={snapshot.phase === 'stopped' ? 'destructive' : 'warning'}>
            {snapshot.phase === 'stopped' ? (
              <TriangleAlertIcon aria-hidden="true" />
            ) : (
              <PauseCircleIcon aria-hidden="true" />
            )}
            <AlertTitle>{snapshot.phase === 'stopped' ? 'Upload stopped' : 'Upload paused'}</AlertTitle>
            <AlertDescription>{snapshot.message}</AlertDescription>
          </Alert>
        ) : null}
        <p className="flex items-center gap-2 text-lg font-bold" aria-live="polite">
          {snapshot.phase === 'finished' && snapshot.counts.failed === 0 ? (
            <CircleCheckIcon aria-hidden="true" className="size-5 shrink-0 text-success" />
          ) : null}
          {headline(snapshot)}
        </p>
        <Progress value={percent}>
          <ProgressLabel className="text-sm font-normal text-muted-foreground">
            {formatBytes(snapshot.sentBytes)} of {formatBytes(snapshot.totalBytes)} to{' '}
            {snapshot.folderName}
            {snapshot.secondsLeft === null ? '' : ` · about ${formatSeconds(snapshot.secondsLeft)} left`}
          </ProgressLabel>
        </Progress>
        <Counts snapshot={snapshot} />
        {snapshot.counts.duplicate > 0 ? (
          <p className="text-sm text-muted-foreground">
            “Already there” means this event has the same photo, in this folder or another. It is not
            copied or moved.
          </p>
        ) : null}
        {unfinished ? (
          <p className="text-muted-foreground">Keep this tab open and the device awake.</p>
        ) : null}
        <div className="flex flex-wrap gap-2">
          {unfinished ? (
            <Button variant="secondary" size="sm" onClick={() => setConfirming(true)}>
              Cancel upload
            </Button>
          ) : (
            <>
              <Link
                href={`/studio/events/${snapshot.eventId}/photos?folder=${snapshot.folderId}`}
                className={buttonVariants({ variant: 'outline', size: 'sm' })}
              >
                See the photos
              </Link>
              <Button variant="ghost" size="sm" onClick={onDiscard}>
                Clear
              </Button>
            </>
          )}
        </div>
      </CardContent>
      <ConfirmDialog
        open={confirming}
        title="Cancel this upload?"
        description="Files already uploaded stay. Choose the same files later to send the rest."
        confirmLabel="Cancel upload"
        destructive
        onConfirm={onDiscard}
        onClose={() => setConfirming(false)}
      />
    </Card>
  );
}

function FileRow({ item, action }: { item: ItemView; action: React.ReactNode }) {
  return (
    <li className="flex min-h-control items-center justify-between gap-3 px-stack py-2">
      <span className="min-w-0">
        <span className="block truncate" title={item.name}>
          {item.name}
        </span>
        {item.error ? <span className="block text-sm text-destructive">{item.error}</span> : null}
      </span>
      <span className="shrink-0">{action}</span>
    </li>
  );
}

export function FileLists({
  snapshot,
  onRetry,
}: {
  snapshot: UploadSnapshot;
  onRetry: (id?: number) => void;
}) {
  const moving = [...snapshot.active, ...snapshot.recent];
  const hidden = snapshot.counts.failed - snapshot.failures.length;
  return (
    <>
      {snapshot.counts.failed > 0 ? (
        <section className="flex flex-col gap-3" aria-label="Failed files">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-bold">{plural(snapshot.counts.failed, 'failed file')}</h2>
            <Button variant="outline" size="sm" onClick={() => onRetry()}>
              Retry all
            </Button>
          </div>
          <Card className="py-0">
            <ul className="divide-y">
              {snapshot.failures.map((item) => (
                <FileRow
                  key={item.id}
                  item={item}
                  action={
                    <Button
                      variant="secondary"
                      size="sm"
                      aria-label={`Retry ${item.name}`}
                      onClick={() => onRetry(item.id)}
                    >
                      Retry
                    </Button>
                  }
                />
              ))}
            </ul>
          </Card>
          {hidden > 0 ? (
            <p className="text-muted-foreground">And {formatCount(hidden)} more.</p>
          ) : null}
        </section>
      ) : null}
      {moving.length > 0 ? (
        <Card className="py-0">
          <ul className="divide-y" aria-label="Files">
            {moving.map((item) => (
              <FileRow
                key={item.id}
                item={item}
                action={
                  item.status === 'done' || item.status === 'duplicate' ? (
                    <Badge variant={item.status === 'done' ? 'success' : 'secondary'}>
                      <CircleCheckIcon aria-hidden="true" />
                      {ROW_LABELS[item.status]}
                    </Badge>
                  ) : (
                    <Badge variant="warning">{item.percent}%</Badge>
                  )
                }
              />
            ))}
          </ul>
        </Card>
      ) : null}
    </>
  );
}
