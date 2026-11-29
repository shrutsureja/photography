'use client';

import { CalendarPlusIcon, PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { PageBody, PageHeader } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { EventStatusBadge } from '@/components/studio/status-badges';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty';
import { formatDate, plural } from '@/features/studio-api/format';
import type { StudioEvent } from '@/features/studio-api/types';
import { EVENT_NAME_MAX } from '@/features/studio-events/limits';
import { NameDialog } from '@/features/studio-events/name-dialog';
import { useCreateEvent, useEvents } from '@/features/studio-events/queries';

function EventCard({ event }: { event: StudioEvent }) {
  return (
    <li>
      <Link href={`/studio/events/${event.id}`} className="block rounded-surface">
        <Card className="transition-colors hover:bg-accent">
          <CardContent className="flex flex-col gap-2">
            <div className="flex items-start justify-between gap-3">
              <h2 className="min-w-0 text-lg font-bold break-words">{event.name}</h2>
              <EventStatusBadge status={event.status} />
            </div>
            <p className="text-muted-foreground">
              {formatDate(event.event_date)} ·{' '}
              {event.photo_count === 0 ? 'No photos yet' : plural(event.photo_count, 'photo')}
            </p>
          </CardContent>
        </Card>
      </Link>
    </li>
  );
}

function CreateEventDialog({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const create = useCreateEvent();
  return (
    <NameDialog
      title="New event"
      description="It starts as a draft: guests cannot see it until you publish it."
      nameLabel="Event name"
      nameMaxLength={EVENT_NAME_MAX}
      dateLabel="Event date"
      submitLabel="Create event"
      pending={create.isPending || create.isSuccess}
      error={create.error}
      onClose={onClose}
      onSubmit={({ name, date }) =>
        create.mutate(
          { name, event_date: date },
          { onSuccess: (event) => router.push(`/studio/events/${event.id}`) },
        )
      }
    />
  );
}

export function EventsScreen() {
  const events = useEvents();
  const [creating, setCreating] = useState(false);

  return (
    <PageBody
      action={
        <Button size="lg" onClick={() => setCreating(true)}>
          <PlusIcon aria-hidden="true" data-icon="inline-start" />
          New event
        </Button>
      }
    >
      <PageHeader title="Events" />
      {events.isPending ? <LoadingState label="Loading events" /> : null}
      {events.isError ? (
        <ErrorState error={events.error} onRetry={() => void events.refetch()} />
      ) : null}
      {events.data?.length === 0 ? (
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <CalendarPlusIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>No events yet</EmptyTitle>
            <EmptyDescription>Create one, add folders, then upload the photos.</EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : null}
      {events.data && events.data.length > 0 ? (
        <ul className="grid gap-3 lg:grid-cols-2">
          {/* The API lists oldest first; the event being worked on is usually the newest. */}
          {[...events.data].reverse().map((event) => (
            <EventCard key={event.id} event={event} />
          ))}
        </ul>
      ) : null}
      {creating ? <CreateEventDialog onClose={() => setCreating(false)} /> : null}
    </PageBody>
  );
}
