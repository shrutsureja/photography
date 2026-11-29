'use client';

import { ArrowLeftIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

import { SelfieCapture } from '@/components/photo/selfie-capture';
import { buttonVariants } from '@/components/ui/button';
import { Screen, ScreenBody, Steps } from '@/components/ui/screen';
import { Skeleton } from '@/components/ui/skeleton';
import { track } from '@/features/analytics/track';
import { useGuestEvent } from '@/features/events/event-context';
import { InAppHint } from '@/features/events/in-app-hint';
import type { GuestSession } from '@/features/guests/api';
import { guestRoutes } from '@/features/guests/routes';
import { SessionGate } from '@/features/guests/session-gate';
import { useSelfieSearch } from '@/features/search/use-selfie-search';

function SelfieSkeleton() {
  return (
    <Screen aria-busy="true">
      <ScreenBody>
        <span role="status" className="sr-only">
          Loading
        </span>
        <Skeleton className="h-control w-full" />
        <Skeleton className="h-9 w-48" />
        <Skeleton className="min-h-80 w-full flex-1 rounded-surface" />
        <Skeleton className="h-control-lg w-full rounded-control" />
        <Skeleton className="h-control w-full rounded-control" />
      </ScreenBody>
    </Screen>
  );
}

function Selfie({ session }: { session: GuestSession }) {
  const { slug } = useGuestEvent();
  const router = useRouter();
  const search = useSelfieSearch(slug, () => router.push(guestRoutes(slug).photos()));

  useEffect(() => {
    if (!session.consented) router.replace(guestRoutes(slug).enter());
  }, [session.consented, router, slug]);

  if (!session.consented) return <SelfieSkeleton />;

  const waiting = search.retryInSeconds !== null;
  return (
    <Screen>
      <ScreenBody className="pb-0">
        <div className="flex items-end gap-4">
          <Link
            href={session.last_search_id ? guestRoutes(slug).photos() : guestRoutes(slug).landing}
            aria-label="Back"
            className={buttonVariants({ variant: 'ghost', size: 'icon' })}
          >
            <ArrowLeftIcon aria-hidden="true" />
          </Link>
          <Steps step={2} total={3} />
        </div>
        <h1 className="text-2xl font-extrabold">
          {search.isSearching && !waiting ? 'Looking for you' : 'Take a selfie'}
        </h1>
        <InAppHint />
        <SelfieCapture
          isSearching={search.isSearching}
          retryInSeconds={search.retryInSeconds}
          rejection={search.rejection}
          problem={search.problem}
          onCancel={search.cancel}
          onRetake={search.cancel}
          onSubmit={(selfie) => void search.search(selfie)}
          onSource={(source) => track(slug, { name: 'selfie_opened', properties: { source } })}
        />
      </ScreenBody>
    </Screen>
  );
}

export function SelfieScreen() {
  return (
    <SessionGate skeleton={<SelfieSkeleton />}>
      {(session) => <Selfie session={session} />}
    </SessionGate>
  );
}
