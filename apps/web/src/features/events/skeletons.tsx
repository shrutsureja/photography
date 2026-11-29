import { Screen, ScreenActions, ScreenBody } from '@/components/ui/screen';
import { Skeleton } from '@/components/ui/skeleton';

/** Same blocks as the landing, so nothing jumps when the event arrives. */
export function LandingSkeleton() {
  return (
    <Screen aria-busy="true">
      <ScreenBody>
        <span role="status" className="sr-only">
          Loading the event
        </span>
        <Skeleton className="h-64 w-full rounded-surface" />
        <Skeleton className="h-10 w-3/4" />
        <Skeleton className="h-6 w-1/2" />
        <Skeleton className="h-6 w-full" />
      </ScreenBody>
      <ScreenActions>
        <Skeleton className="h-control-lg w-full rounded-control" />
        <Skeleton className="h-control-sm w-1/2 self-center rounded-control" />
      </ScreenActions>
    </Screen>
  );
}

const ROWS = [
  [0.67, 1.5],
  [1.5, 0.75],
  [1, 1.33],
  [1.33, 1],
] as const;

export function GallerySkeleton() {
  return (
    <main aria-busy="true" className="mx-auto flex min-h-dvh w-full max-w-5xl flex-col gap-stack">
      <span role="status" className="sr-only">
        Loading photos
      </span>
      <div className="flex flex-col gap-3 px-gutter pt-5">
        <Skeleton className="h-6 w-32" />
        <Skeleton className="h-9 w-56" />
        <Skeleton className="h-13 w-full rounded-control sm:w-80" />
      </div>
      <div className="flex flex-col gap-1 px-1">
        {ROWS.map((row) => (
          <div key={row.join('-')} className="flex gap-1">
            {row.map((ratio) => (
              <Skeleton
                key={ratio}
                className="rounded-tile"
                style={{ flex: `${ratio} 1 0`, aspectRatio: ratio }}
              />
            ))}
          </div>
        ))}
      </div>
    </main>
  );
}
