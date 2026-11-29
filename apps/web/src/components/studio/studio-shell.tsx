'use client';

import {
  ActivityIcon,
  CalendarIcon,
  ChartColumnIcon,
  FolderIcon,
  ImagesIcon,
  LogOutIcon,
  PaletteIcon,
  Share2Icon,
  UploadIcon,
} from 'lucide-react';
import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import type { ComponentType, ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface NavItem {
  href: string;
  label: string;
  icon: ComponentType<{ 'aria-hidden': 'true'; className?: string }>;
}

function eventItems(eventId: string): NavItem[] {
  const base = `/studio/events/${eventId}`;
  return [
    { href: base, label: 'Folders', icon: FolderIcon },
    { href: `${base}/photos`, label: 'Photos', icon: ImagesIcon },
    { href: `${base}/upload`, label: 'Upload', icon: UploadIcon },
    { href: `${base}/share`, label: 'Share', icon: Share2Icon },
    { href: `${base}/theme`, label: 'Theme', icon: PaletteIcon },
    { href: `${base}/stats`, label: 'Statistics', icon: ChartColumnIcon },
  ];
}

function NavLink({ item }: { item: NavItem }) {
  const active = usePathname() === item.href;
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      aria-current={active ? 'page' : undefined}
      className={cn(
        'flex min-h-control-sm items-center gap-2 rounded-control px-2.5 text-sm font-semibold md:px-3 md:text-body text-muted-foreground hover:bg-muted hover:text-foreground',
        active && 'bg-accent font-bold text-accent-foreground',
      )}
    >
      <Icon aria-hidden="true" className="hidden size-4 shrink-0 md:block" />
      {item.label}
    </Link>
  );
}

/** Navigation on top on a phone (wrapping, never scrolling sideways), at the side on a wide screen. */
export function StudioShell({
  email,
  onSignOut,
  banner,
  children,
}: {
  email: string;
  onSignOut: () => void;
  banner?: ReactNode;
  children: ReactNode;
}) {
  const { eventId } = useParams<{ eventId?: string }>();
  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <nav
        aria-label="Studio"
        className="flex flex-wrap gap-1 border-b bg-card p-2 md:sticky md:top-0 md:h-dvh md:w-52 md:shrink-0 md:flex-col md:flex-nowrap md:overflow-y-auto md:border-r md:border-b-0 md:p-3"
      >
        <NavLink item={{ href: '/studio', label: 'Events', icon: CalendarIcon }} />
        {eventId ? eventItems(eventId).map((item) => <NavLink key={item.href} item={item} />) : null}
        <NavLink item={{ href: '/studio/system', label: 'System', icon: ActivityIcon }} />
        <div className="flex items-center gap-2 md:mt-auto md:flex-col md:items-start">
          <span className="hidden max-w-full truncate px-3 text-sm text-muted-foreground md:block" title={email}>
            {email}
          </span>
          {/* An icon on a phone, so the navigation stays two rows high. */}
          <Button variant="ghost" size="sm" className="min-w-control-sm" onClick={onSignOut}>
            <LogOutIcon aria-hidden="true" />
            <span className="sr-only md:not-sr-only">Sign out</span>
          </Button>
        </div>
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        {banner}
        {children}
      </div>
    </div>
  );
}
