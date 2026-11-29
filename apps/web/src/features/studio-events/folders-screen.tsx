'use client';

import { EyeOffIcon, FolderPlusIcon, PencilIcon, PlusIcon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { PageBody, PageHeader, SectionTitle } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { EventStatusBadge } from '@/components/studio/status-badges';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty';
import { formatDate } from '@/features/studio-api/format';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { FolderRow } from '@/features/studio-events/folder-row';
import { EVENT_NAME_MAX, FOLDER_NAME_MAX } from '@/features/studio-events/limits';
import { NameDialog } from '@/features/studio-events/name-dialog';
import { useCreateFolder, useFolders, useUpdateEvent } from '@/features/studio-events/queries';
import { ProgressCard } from '@/features/studio-photos/progress-card';

function NewFolderDialog({ eventId, onClose }: { eventId: string; onClose: () => void }) {
  const create = useCreateFolder(eventId);
  return (
    <NameDialog
      title="New folder"
      description="New folders are private. You can make it public afterwards."
      nameLabel="Folder name"
      nameMaxLength={FOLDER_NAME_MAX}
      submitLabel="Create folder"
      pending={create.isPending}
      error={create.error}
      onClose={onClose}
      onSubmit={({ name }) => create.mutate(name, { onSuccess: onClose })}
    />
  );
}

function EditEventDialog({ onClose }: { onClose: () => void }) {
  const event = useCurrentEvent();
  const update = useUpdateEvent(event.id);
  return (
    <NameDialog
      title="Edit event"
      description="The guest link stays the same."
      nameLabel="Event name"
      nameMaxLength={EVENT_NAME_MAX}
      dateLabel="Event date"
      initial={{ name: event.name, date: event.event_date }}
      submitLabel="Save changes"
      pending={update.isPending}
      error={update.error}
      onClose={onClose}
      onSubmit={({ name, date }) =>
        update.mutate({ name, event_date: date }, { onSuccess: onClose })
      }
    />
  );
}

export function FoldersScreen() {
  const event = useCurrentEvent();
  const folders = useFolders(event.id);
  const [dialog, setDialog] = useState<'folder' | 'event' | null>(null);
  const base = `/studio/events/${event.id}`;
  const hasFolders = (folders.data?.length ?? 0) > 0;

  return (
    <PageBody
      action={
        hasFolders ? (
          <Link href={`${base}/upload`} className={buttonVariants({ size: 'lg' })}>
            <UploadIcon aria-hidden="true" data-icon="inline-start" />
            Upload photos
          </Link>
        ) : (
          <Button size="lg" disabled={!folders.data} onClick={() => setDialog('folder')}>
            <PlusIcon aria-hidden="true" data-icon="inline-start" />
            New folder
          </Button>
        )
      }
    >
      <PageHeader
        title={event.name}
        description={formatDate(event.event_date)}
        aside={
          <>
            <EventStatusBadge status={event.status} />
            <Button variant="ghost" size="sm" onClick={() => setDialog('event')}>
              <PencilIcon aria-hidden="true" data-icon="inline-start" />
              Edit
            </Button>
          </>
        }
      />
      {event.status === 'draft' ? (
        <Alert variant="warning">
          <EyeOffIcon aria-hidden="true" />
          <AlertTitle>Guests cannot see this event yet</AlertTitle>
          <AlertDescription>
            Publish it when the photos are ready.
            <Link href={`${base}/share`} className="flex min-h-control-sm w-fit items-center font-bold">
              Go to Share
            </Link>
          </AlertDescription>
        </Alert>
      ) : null}
      <ProgressCard eventId={event.id} />
      <section className="flex flex-col gap-stack" aria-label="Folders">
        <div className="flex items-center justify-between gap-3">
          <SectionTitle>Folders</SectionTitle>
          {hasFolders ? (
            <Button variant="outline" size="sm" onClick={() => setDialog('folder')}>
              <PlusIcon aria-hidden="true" data-icon="inline-start" />
              New folder
            </Button>
          ) : null}
        </div>
        {folders.isPending ? <LoadingState label="Loading folders" /> : null}
        {folders.isError ? (
          <ErrorState error={folders.error} onRetry={() => void folders.refetch()} />
        ) : null}
        {folders.data?.length === 0 ? (
          <Empty>
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <FolderPlusIcon aria-hidden="true" />
              </EmptyMedia>
              <EmptyTitle>No folders yet</EmptyTitle>
              <EmptyDescription>
                Every photo goes in a folder, such as Ceremony or Family.
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : null}
        {hasFolders ? (
          <Card className="py-0">
            <ul className="divide-y">
              {folders.data?.map((folder) => <FolderRow key={folder.id} folder={folder} />)}
            </ul>
          </Card>
        ) : null}
      </section>
      {dialog === 'folder' ? (
        <NewFolderDialog eventId={event.id} onClose={() => setDialog(null)} />
      ) : null}
      {dialog === 'event' ? <EditEventDialog onClose={() => setDialog(null)} /> : null}
    </PageBody>
  );
}
