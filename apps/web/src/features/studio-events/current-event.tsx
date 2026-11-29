'use client';

import { SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { createContext, type ReactNode, useContext } from 'react';

import { PageBody } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { buttonVariants } from '@/components/ui/button';
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty';
import { isApiError } from '@/features/studio-api/errors';
import type { StudioEvent } from '@/features/studio-api/types';
import { useEvent } from '@/features/studio-events/queries';
import { STUDIO_HOME } from '@/features/studio-auth/session';

const CurrentEvent = createContext<StudioEvent | null>(null);

export function useCurrentEvent(): StudioEvent {
  const event = useContext(CurrentEvent);
  if (!event) throw new Error('useCurrentEvent needs an EventGate above it');
  return event;
}

/** Loads the event of the URL once for every screen under it. */
export function EventGate({ children }: { children: ReactNode }) {
  const { eventId } = useParams<{ eventId: string }>();
  const event = useEvent(eventId);

  if (event.data) return <CurrentEvent value={event.data}>{children}</CurrentEvent>;
  if (event.isPending) return <LoadingState label="Loading the event" />;
  // A malformed id in the URL is a 422: to the photographer it is just as missing.
  if (isApiError(event.error, 404) || isApiError(event.error, 422)) {
    return (
      <PageBody>
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <SearchXIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>Event not found</EmptyTitle>
            <EmptyDescription>It may belong to another account.</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Link href={STUDIO_HOME} className={buttonVariants()}>
              Back to events
            </Link>
          </EmptyContent>
        </Empty>
      </PageBody>
    );
  }
  return (
    <PageBody>
      <ErrorState error={event.error} onRetry={() => void event.refetch()} />
    </PageBody>
  );
}
