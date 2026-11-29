'use client';

import { FolderPlusIcon, FolderUpIcon, ImagePlusIcon, InfoIcon, PlayIcon } from 'lucide-react';
import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { type ChangeEvent, useRef, useState } from 'react';

import { NativeSelect } from '@/components/studio/native-select';
import { PageBody, PageHeader } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button, buttonVariants } from '@/components/ui/button';
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty';
import { Field, FieldDescription, FieldLabel } from '@/components/ui/field';
import { formatCount, plural } from '@/features/studio-api/format';
import type { Folder } from '@/features/studio-api/types';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { useFolders } from '@/features/studio-events/queries';
import { ProgressCard } from '@/features/studio-photos/progress-card';
import { useProgress } from '@/features/studio-photos/queries';
import { ACCEPT_ATTRIBUTE, readSelection, type SkippedFiles } from '@/features/studio-upload/files';
import { FileLists, SessionCard } from '@/features/studio-upload/session-card';
import { isUnfinished, useUpload } from '@/features/studio-upload/upload-provider';

function skippedText({ type, empty, tooLarge }: SkippedFiles): string | null {
  const parts = [
    type > 0 ? `${plural(type, 'file')} not JPEG, PNG or WebP` : null,
    empty > 0 ? plural(empty, 'empty file') : null,
    tooLarge > 0 ? `${plural(tooLarge, 'file')} over 60 MB` : null,
  ].filter(Boolean);
  return parts.length > 0 ? `Left out: ${parts.join(', ')}.` : null;
}

function folderHint(folder: Folder, published: boolean): string {
  if (folder.visibility === 'private') return 'Private: only people with the unlock code see these.';
  return published
    ? 'Public: guests can see these photos as soon as they are ready.'
    : 'Public: guests will see these once the event is published.';
}

export function UploadScreen() {
  const event = useCurrentEvent();
  const router = useRouter();
  const pathname = usePathname();
  const requested = useSearchParams().get('folder');
  const folders = useFolders(event.id);
  const { session, snapshot, start, discard } = useUpload();
  const filesInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const mine = snapshot?.eventId === event.id ? snapshot : null;
  const elsewhere = snapshot && isUnfinished(snapshot) && !mine ? snapshot : null;
  const busyFolder = mine && isUnfinished(mine) ? mine.folderId : null;
  const wanted = busyFolder ?? requested;
  // With several folders nothing is preselected: a private set must not land in a public one.
  const only = folders.data?.length === 1 ? folders.data[0] : undefined;
  const folder = folders.data?.find((item) => item.id === wanted) ?? only;
  const progress = useProgress(event.id, mine !== null && isUnfinished(mine));
  const unfinishedEarlier = progress.data?.counts.pending_upload ?? 0;

  function choose(change: ChangeEvent<HTMLInputElement>) {
    const input = change.currentTarget;
    const selection = readSelection(input.files ?? []);
    // Cleared so that choosing the same folder again is noticed.
    input.value = '';
    if (!folder) return;
    const skipped = skippedText(selection.skipped);
    if (selection.accepted.length === 0) {
      setNotice(`No photos to upload. ${skipped ?? ''}`.trim());
      return;
    }
    setNotice(skipped);
    start(
      { eventId: event.id, folderId: folder.id, folderName: folder.name },
      selection.accepted,
    );
  }

  if (folders.isPending) return <LoadingState label="Loading folders" />;
  if (!folders.data) {
    return (
      <PageBody>
        <ErrorState error={folders.error} onRetry={() => void folders.refetch()} />
      </PageBody>
    );
  }
  if (folders.data.length === 0) {
    return (
      <PageBody>
        <PageHeader title="Upload" description={event.name} />
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <FolderPlusIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>Make a folder first</EmptyTitle>
            <EmptyDescription>Every photo goes in a folder.</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Link href={`/studio/events/${event.id}`} className={buttonVariants()}>
              Go to folders
            </Link>
          </EmptyContent>
        </Empty>
      </PageBody>
    );
  }

  const paused = mine?.phase === 'paused';
  const blocked = !folder || elsewhere !== null;

  return (
    <PageBody
      action={
        paused ? (
          <Button size="lg" onClick={() => session?.resume()}>
            <PlayIcon aria-hidden="true" data-icon="inline-start" />
            Resume upload
          </Button>
        ) : (
          <Button size="lg" disabled={blocked} onClick={() => filesInput.current?.click()}>
            <ImagePlusIcon aria-hidden="true" data-icon="inline-start" />
            {busyFolder ? 'Add photos' : 'Choose photos'}
          </Button>
        )
      }
    >
      <PageHeader title="Upload" description={event.name} />
      {elsewhere ? (
        <Alert variant="warning">
          <InfoIcon aria-hidden="true" />
          <AlertTitle>Another upload is going</AlertTitle>
          <AlertDescription>
            <Link href={`/studio/events/${elsewhere.eventId}/upload`}>
              Finish or cancel the upload to {elsewhere.folderName}
            </Link>{' '}
            first.
          </AlertDescription>
        </Alert>
      ) : null}
      {!snapshot && unfinishedEarlier > 0 ? (
        <Alert variant="warning">
          <InfoIcon aria-hidden="true" />
          <AlertTitle>An earlier upload did not finish</AlertTitle>
          <AlertDescription>
            {formatCount(unfinishedEarlier)} files are still missing. Choose the same folder and the
            same files again to continue: finished photos are skipped.
          </AlertDescription>
        </Alert>
      ) : null}
      <div className="flex flex-col gap-stack lg:max-w-xl">
        <Field>
          <FieldLabel htmlFor="upload-folder">Upload into</FieldLabel>
          <NativeSelect
            id="upload-folder"
            value={folder?.id ?? ''}
            disabled={busyFolder !== null}
            onChange={(change) =>
              router.replace(`${pathname}?folder=${change.target.value}`, { scroll: false })
            }
          >
            {folder ? null : <option value="">Choose a folder</option>}
            {folders.data.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} ({item.visibility})
              </option>
            ))}
          </NativeSelect>
          <FieldDescription>
            {folder
              ? folderHint(folder, event.status === 'published')
              : 'Choose where these photos go.'}
          </FieldDescription>
        </Field>
        <Button
          variant="outline"
          className="self-start"
          disabled={blocked}
          onClick={() => folderInput.current?.click()}
        >
          <FolderUpIcon aria-hidden="true" data-icon="inline-start" />
          Choose a whole folder
        </Button>
        <p className="text-muted-foreground">JPEG, PNG or WebP, up to 60 MB each.</p>
        <input
          ref={filesInput}
          type="file"
          multiple
          accept={ACCEPT_ATTRIBUTE}
          className="sr-only"
          tabIndex={-1}
          aria-label="Choose photos"
          onChange={choose}
        />
        <input
          ref={(node) => {
            folderInput.current = node;
            // Not in React's attribute types: it makes the picker choose a folder.
            node?.setAttribute('webkitdirectory', '');
          }}
          type="file"
          multiple
          className="sr-only"
          tabIndex={-1}
          aria-label="Choose a folder of photos"
          onChange={choose}
        />
      </div>
      {notice ? (
        <Alert>
          <InfoIcon aria-hidden="true" />
          <AlertDescription>{notice}</AlertDescription>
        </Alert>
      ) : null}
      {mine ? (
        <>
          <SessionCard snapshot={mine} onDiscard={discard} />
          <FileLists snapshot={mine} onRetry={(id) => session?.retry(id)} />
        </>
      ) : null}
      <section className="flex flex-col gap-3" aria-label="Processing">
        <h2 className="text-lg font-bold">Processing</h2>
        <ProgressCard eventId={event.id} />
        {progress.data && Object.values(progress.data.counts).every((count) => count === 0) ? (
          <p className="text-muted-foreground">Photos appear here once they are uploaded.</p>
        ) : null}
      </section>
    </PageBody>
  );
}
