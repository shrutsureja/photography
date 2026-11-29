import { cn } from '@/lib/utils';
import type { CoverLayout } from '@/styles/themes/registry';

/** Up to two initials of the event name, such as "M K" for "Meera & Kabir". */
export function initials(name: string): string {
  return name
    .split(/\s+/)
    .map((word) => word.match(/\p{L}/u)?.[0]?.toUpperCase())
    .filter((letter) => letter !== undefined)
    .slice(0, 2)
    .join(' ');
}

/** The cover photo, or the theme's colours while there is none. The box is the same either way. */
function Panel({
  url,
  className,
  label,
}: {
  url: string | null;
  className: string;
  label?: string;
}) {
  return (
    <div
      className={cn(
        'relative flex items-center justify-center overflow-hidden font-heading text-3xl font-extrabold text-art-foreground',
        className,
      )}
    >
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element -- the API's own URL
        <img src={url} alt="" className="absolute inset-0 size-full object-cover" />
      ) : label ? (
        <span aria-hidden="true">{label}</span>
      ) : null}
    </div>
  );
}

const GRID_BLOCKS = ['bg-art-1', 'bg-art-2', 'bg-art-3', 'bg-art-2', 'bg-art-3', 'bg-art-1'] as const;

export function EventCover({
  layout,
  url,
  name,
}: {
  layout: CoverLayout;
  url: string | null;
  name: string;
}) {
  const letters = initials(name);
  switch (layout) {
    case 'arch':
      return (
        <Panel
          url={url}
          label={letters}
          className="h-72 w-60 shrink-0 self-center rounded-t-full rounded-b-surface border-8 border-cta bg-art-1"
        />
      );
    case 'framed':
      return (
        <div className="shrink-0 rounded-surface border border-input p-2.5">
          <Panel url={url} label={letters} className="h-64 rounded-tile bg-art-1" />
        </div>
      );
    case 'full':
      return <Panel url={url} label={letters} className="min-h-72 flex-1 bg-art-1" />;
    case 'grid':
      if (url) return <Panel url={url} className="h-64 shrink-0 bg-art-1" />;
      return (
        <div aria-hidden="true" className="grid shrink-0 grid-cols-3 gap-0.5">
          {GRID_BLOCKS.map((colour, index) => (
            <div key={index} className={cn('h-32', colour)} />
          ))}
        </div>
      );
    case 'mosaic':
      if (url) return <Panel url={url} className="h-64 shrink-0 rounded-surface bg-art-1" />;
      return (
        <div aria-hidden="true" className="flex h-64 shrink-0 gap-1">
          <Panel url={null} className="flex-2 rounded-surface bg-art-3" />
          <div className="flex flex-1 flex-col gap-1">
            <Panel url={null} className="flex-1 rounded-surface bg-art-1" />
            <Panel url={null} className="flex-1 rounded-surface bg-art-2" />
          </div>
        </div>
      );
  }
}
