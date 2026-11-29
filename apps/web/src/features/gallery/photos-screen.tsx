'use client';

import { useSearchParams } from 'next/navigation';

import { useGuestEvent } from '@/features/events/event-context';
import { GallerySkeleton } from '@/features/events/skeletons';
import { AllPhotos } from '@/features/gallery/all-photos';
import { canBrowse } from '@/features/gallery/gallery-layout';
import { MyPhotos } from '@/features/gallery/my-photos';
import { SessionGate } from '@/features/guests/session-gate';

export function PhotosScreen() {
  const { event } = useGuestEvent();
  const wantsAll = useSearchParams().get('tab') === 'all';

  return (
    <SessionGate next={wantsAll ? 'all' : 'mine'} skeleton={<GallerySkeleton />}>
      {(session) =>
        // A guest who may not browse never gets the All tab, whatever the URL says.
        wantsAll && canBrowse(event.browse_public, session) ? (
          <AllPhotos session={session} />
        ) : (
          <MyPhotos session={session} />
        )
      }
    </SessionGate>
  );
}
