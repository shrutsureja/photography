'use client';

import { LinkIcon, WifiOffIcon } from 'lucide-react';
import { usePathname } from 'next/navigation';
import { type ReactNode, useEffect, useMemo, useRef } from 'react';

import { Button } from '@/components/ui/button';
import { MessageScreen } from '@/components/ui/message-screen';
import { track } from '@/features/analytics/track';
import { usePublicEvent } from '@/features/events/api';
import { GuestEventContext } from '@/features/events/event-context';
import { GallerySkeleton, LandingSkeleton } from '@/features/events/skeletons';
import { isApiError } from '@/lib/api/client';
import { isInAppBrowser } from '@/lib/in-app-browser';
import { resolveTheme } from '@/styles/themes/registry';

/**
 * Everything under `/e/[slug]`: loads the event once, puts its theme on the document and reports
 * that the link was opened.
 */
export function GuestShell({ slug, children }: { slug: string; children: ReactNode }) {
  const { data: event, error, refetch, isFetching } = usePublicEvent(slug);
  const pathname = usePathname();
  const themeKey = event?.theme;
  const theme = useMemo(() => resolveTheme(themeKey), [themeKey]);
  const value = useMemo(
    () => (event ? { slug, event, theme } : null),
    [slug, event, theme],
  );

  const opened = useRef(false);
  const loaded = Boolean(event);
  useEffect(() => {
    // After the event has loaded, so the visitor cookie it sets is already there.
    if (!loaded || opened.current) return;
    opened.current = true;
    track(slug, { name: 'link_opened', properties: { in_app: isInAppBrowser(navigator.userAgent) } });
  }, [loaded, slug]);

  const gone = isApiError(error, 404);

  function body(): ReactNode {
    if (gone) {
      return (
        <MessageScreen
          icon={<LinkIcon aria-hidden="true" />}
          title="This link does not work"
          description="Check that you opened the whole link, or ask the person who sent it for a new one."
        />
      );
    }
    // A failed refresh must not throw away an event that is already on screen.
    if (value) {
      return <GuestEventContext value={value}>{children}</GuestEventContext>;
    }
    if (error) {
      return (
        <MessageScreen
          icon={<WifiOffIcon aria-hidden="true" />}
          title="The event did not load"
          description="Check your connection and try again."
          actions={
            <Button size="lg" disabled={isFetching} onClick={() => void refetch()}>
              Try again
            </Button>
          }
        />
      );
    }
    return pathname.endsWith('/photos') ? <GallerySkeleton /> : <LandingSkeleton />;
  }

  const themed = value !== null && !gone;
  return (
    <div
      data-guest-root={themed || undefined}
      data-theme={themed ? theme.key : undefined}
      // No web font is asked for until it is known which theme's is needed.
      data-guest-loading={(!event && !error) || undefined}
    >
      {body()}
    </div>
  );
}
