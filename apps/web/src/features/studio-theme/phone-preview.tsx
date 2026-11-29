import { Button } from '@/components/ui/button';
import { formatDate } from '@/features/studio-api/format';
import type { CoverLayout, EventTheme } from '@/styles/themes/registry';
import { cn } from '@/lib/utils';

/** Gradient-free colour blocks stand in for the couple's photos: no real faces in the app. */
const COVERS: Record<CoverLayout, { frame: string; tiles: string[] }> = {
  mosaic: {
    frame: 'grid h-40 grid-cols-3 grid-rows-2 gap-1',
    tiles: ['col-span-2 row-span-2 bg-art-1', 'bg-art-2', 'bg-art-3'],
  },
  arch: { frame: 'mx-auto flex h-48 w-36', tiles: ['flex-1 rounded-capture bg-art-1'] },
  grid: {
    frame: 'grid h-40 grid-cols-2 grid-rows-2 gap-1',
    tiles: ['bg-art-1', 'bg-art-2', 'bg-art-3', 'bg-art-1'],
  },
  full: { frame: 'flex h-56', tiles: ['flex-1 bg-art-1'] },
  framed: { frame: 'flex h-40 rounded-surface border bg-card p-2', tiles: ['flex-1 rounded-tile bg-art-1'] },
};

/** The guest's first screen in a chosen theme, as a picture: nothing in it can be pressed. */
export function PhonePreview({
  theme,
  eventName,
  eventDate,
}: {
  theme: EventTheme;
  eventName: string;
  eventDate: string;
}) {
  const cover = COVERS[theme.coverLayout];
  return (
    <figure className="flex w-full max-w-xs flex-col items-center gap-2 self-center">
      <div className="w-full overflow-hidden rounded-surface border-8 border-stage shadow-overlay">
        <div
          // Themes this subtree only: the studio keeps its own look.
          data-theme={theme.key}
          data-density="guest"
          inert
          className="flex aspect-9/16 flex-col overflow-hidden"
        >
          <div className="flex flex-1 flex-col gap-stack bg-hero p-gutter text-hero-foreground">
            <div className={cover.frame}>
              {cover.tiles.map((tile, index) => (
                <span key={index} className={cn('rounded-tile', tile)} />
              ))}
            </div>
            <div className="flex flex-col gap-1 text-center">
              <p className="font-heading text-2xl font-extrabold break-words">{eventName}</p>
              <p>{formatDate(eventDate)}</p>
            </div>
            <Button variant="cta" size="lg" className="mt-auto w-full" tabIndex={-1}>
              Find my photos
            </Button>
          </div>
        </div>
      </div>
      <figcaption className="text-sm text-muted-foreground">
        Preview of {theme.name}. The guest page uses your photos and may differ in detail.
      </figcaption>
    </figure>
  );
}
