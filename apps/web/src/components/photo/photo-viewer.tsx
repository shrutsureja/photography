'use client';

import 'yet-another-react-lightbox/styles.css';

import { DownloadIcon, UserXIcon } from 'lucide-react';
import Lightbox from 'yet-another-react-lightbox';
import Zoom from 'yet-another-react-lightbox/plugins/zoom';

import type { GalleryPhoto } from '@/components/photo/types';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';

export interface PhotoViewerProps {
  photos: readonly GalleryPhoto[];
  /** Index of the open photo, or null when closed. The screen keeps it in the URL. */
  index: number | null;
  onIndexChange: (index: number) => void;
  onClose: () => void;
  /** The caller asks the API for a fresh download URL and uses it at once. */
  onDownload: (photo: GalleryPhoto) => void;
  isDownloading?: boolean;
  /** Shown on the "My photos" tab only. */
  onNotMe?: (photo: GalleryPhoto) => void;
}

const VIEWER_THEME = {
  '--yarl__color_backdrop': 'var(--stage)',
  '--yarl__color_button': 'var(--stage-muted-foreground)',
  '--yarl__color_button_active': 'var(--stage-foreground)',
  '--yarl__button_filter': 'none',
} as const;

/** Space the action bar takes, so it never covers the photo. */
const SLIDE_PADDING = { paddingBottom: 'calc(var(--control-height-lg) + var(--page-gutter) * 2)' };

export function PhotoViewer({
  photos,
  index,
  onIndexChange,
  onClose,
  onDownload,
  isDownloading = false,
  onNotMe,
}: PhotoViewerProps) {
  const current = index === null ? undefined : photos[index];

  return (
    <Lightbox
      open={current !== undefined}
      index={index ?? 0}
      close={onClose}
      slides={photos.map((photo) => ({
        src: photo.preview_url,
        width: photo.width,
        height: photo.height,
        alt: '',
      }))}
      plugins={[Zoom]}
      carousel={{ finite: true, preload: 2 }}
      controller={{ closeOnPullDown: true }}
      on={{ view: ({ index: viewed }) => onIndexChange(viewed) }}
      styles={{ root: VIEWER_THEME, slide: SLIDE_PADDING }}
      render={{
        controls: () =>
          current ? (
            <div
              data-stage
              className="absolute inset-x-0 bottom-0 flex justify-center gap-3 p-gutter pb-[max(var(--page-gutter),env(safe-area-inset-bottom))]"
            >
              {onNotMe ? (
                <Button variant="stage-outline" size="lg" onClick={() => onNotMe(current)}>
                  <UserXIcon aria-hidden="true" data-icon="inline-start" />
                  Not me
                </Button>
              ) : null}
              <Button
                variant="stage"
                size="lg"
                className="max-w-xs flex-1"
                disabled={isDownloading}
                onClick={() => onDownload(current)}
              >
                {isDownloading ? (
                  <Spinner data-icon="inline-start" />
                ) : (
                  <DownloadIcon aria-hidden="true" data-icon="inline-start" />
                )}
                {isDownloading ? 'Preparing' : 'Download'}
              </Button>
            </div>
          ) : null,
      }}
    />
  );
}
