'use client';

import 'react-photo-album/rows.css';

import { ImagesIcon, TriangleAlertIcon } from 'lucide-react';
import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { RowsPhotoAlbum } from 'react-photo-album';

import type { GalleryPhoto } from '@/components/photo/types';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty';
import { Skeleton } from '@/components/ui/skeleton';
import { Spinner } from '@/components/ui/spinner';

export type PhotoGridStatus = 'loading' | 'error' | 'ready';

export interface PhotoGridProps {
  photos: readonly GalleryPhoto[];
  status: PhotoGridStatus;
  onOpen: (index: number) => void;
  onRetry: () => void;
  emptyTitle: string;
  emptyDescription: string;
  /** What to do from the empty state, such as retaking the selfie. */
  emptyAction?: ReactNode;
  hasMore?: boolean;
  isLoadingMore?: boolean;
  loadFailed?: boolean;
  /** Also called by itself as the guest nears the end. */
  onLoadMore?: () => void;
}

/** A single leftover photo must not fill the screen. */
const SINGLE_ROW_MAX_RATIO = 1.5;
const SKELETON_ROWS = [
  [0.67, 1.5],
  [1.5, 0.75],
  [1, 1.33],
  [1.33, 1],
] as const;

interface GridMetrics {
  gap: number;
  rowHeight: number | undefined;
}

/** The layout needs numbers, so they are read from the density tokens in effect on the grid. */
function useGridMetrics(): [GridMetrics | null, (node: HTMLDivElement | null) => void] {
  const [metrics, setMetrics] = useState<GridMetrics | null>(null);
  const measure = useCallback((node: HTMLDivElement | null) => {
    if (!node) return;
    const style = getComputedStyle(node);
    const gap = Number.parseFloat(style.getPropertyValue('--tile-gap'));
    const rowHeight = Number.parseFloat(style.getPropertyValue('--tile-row-height'));
    setMetrics({ gap: gap || 0, rowHeight: rowHeight || undefined });
  }, []);
  return [metrics, measure];
}

function GridSkeleton() {
  return (
    <div role="status" aria-label="Loading photos" className="flex flex-col gap-1">
      {SKELETON_ROWS.map((row) => (
        <div key={row.join('-')} className="flex gap-1">
          {row.map((ratio) => (
            <Skeleton key={ratio} className="rounded-tile" style={{ flex: `${ratio} 1 0`, aspectRatio: ratio }} />
          ))}
        </div>
      ))}
    </div>
  );
}

/** Asks for the next page as the end comes near. The button stays for anyone the observer misses. */
function MoreButton({
  isLoading,
  failed,
  onLoadMore,
}: {
  isLoading: boolean;
  /** After a failure only a tap tries again, or the observer would ask forever. */
  failed: boolean;
  onLoadMore: () => void;
}) {
  const [node, setNode] = useState<HTMLButtonElement | null>(null);
  const load = useRef(onLoadMore);
  useEffect(() => {
    load.current = onLoadMore;
  });
  useEffect(() => {
    // Reconnected after each page, so a button that is still in view asks again.
    if (!node || isLoading || failed || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        observer.disconnect();
        load.current();
      },
      { rootMargin: '600px' },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [node, isLoading, failed]);

  return (
    <Button
      ref={setNode}
      variant="outline"
      onClick={onLoadMore}
      disabled={isLoading}
      className="self-center"
    >
      {isLoading ? <Spinner data-icon="inline-start" /> : null}
      {isLoading ? 'Loading' : failed ? 'More photos did not load. Try again' : 'Show more photos'}
    </Button>
  );
}

/** Justified rows. Photos keep their aspect ratio and are never cropped. */
export function PhotoGrid({
  photos,
  status,
  onOpen,
  onRetry,
  emptyTitle,
  emptyDescription,
  emptyAction,
  hasMore = false,
  isLoadingMore = false,
  loadFailed = false,
  onLoadMore,
}: PhotoGridProps) {
  const [metrics, measure] = useGridMetrics();

  if (status === 'loading') return <GridSkeleton />;

  if (status === 'error') {
    return (
      <div className="flex flex-col items-start gap-stack">
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden="true" />
          <AlertTitle>Photos did not load</AlertTitle>
          <AlertDescription>Check your connection and try again.</AlertDescription>
        </Alert>
        <Button onClick={onRetry}>Try again</Button>
      </div>
    );
  }

  if (photos.length === 0) {
    return (
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <ImagesIcon aria-hidden="true" />
          </EmptyMedia>
          <EmptyTitle>{emptyTitle}</EmptyTitle>
          <EmptyDescription>{emptyDescription}</EmptyDescription>
        </EmptyHeader>
        {emptyAction ? <EmptyContent>{emptyAction}</EmptyContent> : null}
      </Empty>
    );
  }

  const album = photos.map((photo) => ({
    key: photo.id,
    src: photo.thumb_url,
    width: photo.width,
    height: photo.height,
    alt: '',
  }));

  return (
    <div ref={measure} className="flex flex-col gap-stack">
      {metrics ? (
        <RowsPhotoAlbum
          photos={album}
          spacing={metrics.gap}
          targetRowHeight={metrics.rowHeight}
          rowConstraints={
            metrics.rowHeight
              ? { singleRowMaxHeight: metrics.rowHeight * SINGLE_ROW_MAX_RATIO }
              : undefined
          }
          onClick={({ index }) => onOpen(index)}
          componentsProps={{
            button: ({ index }) => ({
              'aria-label': `Open photo ${index + 1} of ${photos.length}`,
              className: 'rounded-tile',
              style: { padding: 0 },
            }),
            image: { loading: 'lazy', decoding: 'async', className: 'rounded-tile bg-muted' },
          }}
        />
      ) : null}
      {hasMore && onLoadMore ? (
        <MoreButton isLoading={isLoadingMore} failed={loadFailed} onLoadMore={onLoadMore} />
      ) : null}
    </div>
  );
}
