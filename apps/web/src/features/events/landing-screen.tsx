'use client';

import Link from 'next/link';

import { buttonVariants } from '@/components/ui/button';
import { Screen, ScreenActions } from '@/components/ui/screen';
import { useGuestEvent } from '@/features/events/event-context';
import { EventCover } from '@/features/events/event-cover';
import { InAppHint } from '@/features/events/in-app-hint';
import { useSession } from '@/features/guests/api';
import { guestRoutes } from '@/features/guests/routes';
import { formatEventDate, formatPhotoCount } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { CoverLayout } from '@/styles/themes/registry';

interface Presentation {
  /** The cover runs to the screen edges. */
  bleed: boolean;
  centred: boolean;
  titleFirst: boolean;
  /** The cover fills the height there is, with the title on it. */
  full: boolean;
}

const PRESENTATION: Record<CoverLayout, Presentation> = {
  mosaic: { bleed: false, centred: false, titleFirst: false, full: false },
  arch: { bleed: false, centred: true, titleFirst: true, full: false },
  framed: { bleed: false, centred: true, titleFirst: false, full: false },
  full: { bleed: true, centred: false, titleFirst: false, full: true },
  grid: { bleed: true, centred: false, titleFirst: true, full: false },
};

export function LandingScreen() {
  const { slug, event, theme } = useGuestEvent();
  const { data: session } = useSession(slug);
  const routes = guestRoutes(slug);
  const { bleed, centred, titleFirst, full } = PRESENTATION[theme.coverLayout];

  // A returning guest goes straight to where they were.
  const returning = Boolean(session?.last_search_id);
  const start = returning ? routes.photos() : session?.consented ? routes.selfie : routes.enter();
  const browse = session ? routes.photos('all') : routes.enter('all');

  const title = (
    <h1 className="px-gutter text-cover font-extrabold break-words">{event.name}</h1>
  );

  return (
    <div data-hero className="min-h-dvh bg-hero text-hero-foreground">
      <Screen>
        <div
          className={cn(
            'flex flex-1 flex-col gap-stack',
            // A full cover starts at the top edge.
            full ? 'pb-4' : 'py-4',
            centred && 'items-stretch text-center',
          )}
        >
          <InAppHint className="mx-4 w-auto" />
          {titleFirst ? title : null}
          <div className={cn('relative flex flex-col', !bleed && 'px-gutter', full && 'flex-1')}>
            <EventCover layout={theme.coverLayout} url={event.cover_url} name={event.name} />
            {full ? (
              <div className="absolute inset-x-0 bottom-0 bg-stage py-4 text-stage-foreground">
                {title}
              </div>
            ) : null}
          </div>
          {titleFirst || full ? null : title}
          <div className="flex flex-col gap-2 px-gutter">
            <p>
              {formatEventDate(event.event_date)}
              {' · '}
              {event.photo_count > 0
                ? formatPhotoCount(event.photo_count)
                : 'Photos are on the way'}
            </p>
            <p className="text-lg">Take one selfie and see every photo you are in.</p>
          </div>
        </div>
        <ScreenActions className="bg-hero">
          <Link href={start} className={buttonVariants({ variant: 'cta', size: 'lg' })}>
            {returning ? 'See my photos' : 'Find my photos'}
          </Link>
          {event.browse_public || session?.unlocked ? (
            <Link href={browse} className={buttonVariants({ variant: 'hero-link' })}>
              Browse all photos
            </Link>
          ) : null}
        </ScreenActions>
      </Screen>
    </div>
  );
}
