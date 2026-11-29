'use client';

import type { ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useGuestEvent } from '@/features/events/event-context';
import { InAppHint } from '@/features/events/in-app-hint';
import type { GuestSession } from '@/features/guests/api';
import { EraseDialog } from '@/features/guests/erase-dialog';
import type { GalleryTab } from '@/features/guests/routes';
import { UnlockDialog } from '@/features/guests/unlock-dialog';

export function canBrowse(browsePublic: boolean, session: GuestSession): boolean {
  return browsePublic || session.unlocked;
}

/** Tabs live in the URL, replaced in place so that back leaves the gallery. */
function selectTab(tab: GalleryTab): void {
  const url = new URL(window.location.href);
  url.search = tab === 'all' ? '?tab=all' : '';
  window.history.replaceState(null, '', `${url.pathname}${url.search}`);
}

/** The frame around both tabs: heading, tabs, content, quiet links and the action bar. */
export function GalleryLayout({
  session,
  tab,
  heading,
  links,
  actions,
  children,
}: {
  session: GuestSession;
  tab: GalleryTab;
  /** Null while the number it names is still loading. */
  heading: string | null;
  links?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const { slug, event } = useGuestEvent();
  const browsing = canBrowse(event.browse_public, session);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-5xl flex-col">
      <header className="flex flex-col gap-1 px-gutter pt-5">
        <p className="text-muted-foreground">{event.name}</p>
        <h1 className="flex min-h-9 items-center text-2xl font-extrabold">
          {heading ?? <Skeleton className="h-8 w-48" />}
        </h1>
      </header>
      <Tabs
        value={tab}
        onValueChange={(value) => selectTab(value === 'all' ? 'all' : 'mine')}
        className="flex-1 pt-3"
      >
        {browsing ? (
          <TabsList className="mx-gutter w-auto sm:w-80">
            <TabsTrigger value="mine">My photos</TabsTrigger>
            <TabsTrigger value="all">All photos</TabsTrigger>
          </TabsList>
        ) : null}
        <InAppHint className="mx-gutter w-auto" />
        <TabsContent value={tab} className="flex flex-col gap-stack px-1">
          {children}
          <div className="mt-auto flex flex-col items-center pb-2">
            {links}
            {session.unlocked ? null : (
              <UnlockDialog
                slug={slug}
                trigger={<Button variant="link">Have a code for private photos?</Button>}
              />
            )}
            <EraseDialog slug={slug} />
          </div>
        </TabsContent>
      </Tabs>
      {actions ? (
        <div className="sticky bottom-0 z-10 border-t bg-card px-gutter pt-3 pb-[max(var(--page-gutter),env(safe-area-inset-bottom))]">
          <div className="mx-auto flex w-full max-w-md gap-2">{actions}</div>
        </div>
      ) : null}
    </main>
  );
}
