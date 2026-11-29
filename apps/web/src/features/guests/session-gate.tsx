'use client';

import { WifiOffIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { Button } from '@/components/ui/button';
import { MessageScreen } from '@/components/ui/message-screen';
import { useGuestEvent } from '@/features/events/event-context';
import { forgetPhotos, type GuestSession, useSession } from '@/features/guests/api';
import { type GalleryTab, guestRoutes } from '@/features/guests/routes';

/**
 * Renders a screen only for a guest with a session, and sends anyone else to enter. Nothing a
 * previous session loaded survives its end.
 */
export function SessionGate({
  next,
  skeleton,
  children,
}: {
  /** The tab to return to after entering. */
  next?: GalleryTab;
  skeleton: ReactNode;
  children: (session: GuestSession) => ReactNode;
}) {
  const { slug } = useGuestEvent();
  const { data: session, isError, isFetching, refetch } = useSession(slug);
  const router = useRouter();
  const client = useQueryClient();
  const hadSession = useRef(false);

  useEffect(() => {
    if (session) hadSession.current = true;
    if (session !== null) return;
    forgetPhotos(client, slug);
    router.replace(guestRoutes(slug).enter(next, hadSession.current));
  }, [session, client, router, slug, next]);

  if (session) return children(session);
  if (session === undefined && isError) {
    return (
      <MessageScreen
        icon={<WifiOffIcon aria-hidden="true" />}
        title="That did not load"
        description="Check your connection and try again."
        actions={
          <Button size="lg" disabled={isFetching} onClick={() => void refetch()}>
            Try again
          </Button>
        }
      />
    );
  }
  return skeleton;
}
