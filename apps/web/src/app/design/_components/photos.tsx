'use client';

import { useState } from 'react';
import { toast } from 'sonner';

import { Block, Section } from '@/app/design/_components/layout';
import { makeMockPhotos } from '@/app/design/_components/mock-photos';
import { DownloadAll, type DownloadAllState, type DownloadSize } from '@/components/photo/download-all';
import { PhotoGrid } from '@/components/photo/photo-grid';
import { PhotoViewer } from '@/components/photo/photo-viewer';
import { SelfieCapture, type SelfieRejection } from '@/components/photo/selfie-capture';
import { Button } from '@/components/ui/button';

const PAGE_SIZE = 12;
const PHOTOS = makeMockPhotos(36);
const FAKE_SEARCH_MS = 1500;

const noop = () => undefined;
const EMPTY_COPY = {
  emptyTitle: 'No photos of you yet',
  emptyDescription: 'Try a clearer selfie, facing the light.',
};

function Gallery() {
  const [shown, setShown] = useState(PAGE_SIZE);
  const [open, setOpen] = useState<number | null>(null);
  const photos = PHOTOS.slice(0, shown);

  return (
    <>
      <Block title="Photo grid: loaded, with more to load">
        <PhotoGrid
          {...EMPTY_COPY}
          status="ready"
          photos={photos}
          onOpen={setOpen}
          onRetry={noop}
          hasMore={shown < PHOTOS.length}
          onLoadMore={() => setShown((count) => count + PAGE_SIZE)}
        />
        <PhotoViewer
          photos={photos}
          index={open}
          onIndexChange={setOpen}
          onClose={() => setOpen(null)}
          onDownload={() => toast.success('Download requested (mock)')}
          onNotMe={() => toast('Marked as not you (mock)')}
        />
      </Block>
      <Block title="Photo grid: loading more">
        <PhotoGrid
          {...EMPTY_COPY}
          status="ready"
          photos={PHOTOS.slice(0, 3)}
          onOpen={noop}
          onRetry={noop}
          hasMore
          isLoadingMore
          onLoadMore={noop}
        />
      </Block>
      <Block title="Photo grid: loading">
        <PhotoGrid {...EMPTY_COPY} status="loading" photos={[]} onOpen={noop} onRetry={noop} />
      </Block>
      <Block title="Photo grid: empty">
        <PhotoGrid
          {...EMPTY_COPY}
          status="ready"
          photos={[]}
          onOpen={noop}
          onRetry={noop}
          emptyAction={<Button>Retake selfie</Button>}
        />
      </Block>
      <Block title="Photo grid: error">
        <PhotoGrid
          {...EMPTY_COPY}
          status="error"
          photos={[]}
          onOpen={noop}
          onRetry={() => toast('Retrying (mock)')}
        />
      </Block>
    </>
  );
}

function Selfie() {
  const [isSearching, setSearching] = useState(false);
  const [rejection, setRejection] = useState<SelfieRejection | null>('multiple_faces');

  function fakeSearch(): void {
    setSearching(true);
    window.setTimeout(() => {
      setSearching(false);
      toast.success('Search finished (mock). The selfie was not sent anywhere.');
    }, FAKE_SEARCH_MS);
  }

  return (
    <>
      <Block title="Selfie capture: live">
        <SelfieCapture className="max-w-sm" isSearching={isSearching} onSubmit={fakeSearch} />
      </Block>
      <Block title="Selfie capture: refused by the search">
        <SelfieCapture
          className="max-w-sm"
          rejection={rejection}
          onRetake={() => setRejection(null)}
          onSubmit={noop}
        />
      </Block>
      <Block title="Selfie capture: server busy">
        <SelfieCapture className="max-w-sm" isSearching retryInSeconds={5} onSubmit={noop} />
      </Block>
    </>
  );
}

const DOWNLOAD_STATES: readonly DownloadAllState[] = [
  { status: 'idle' },
  { status: 'queued', place: 3 },
  { status: 'building', percent: 60 },
  {
    status: 'ready',
    parts: [
      { id: 'part-1', bytes: 48_000_000, photoCount: 200 },
      { id: 'part-2', bytes: 12_000_000, photoCount: 37 },
    ],
  },
  { status: 'failed' },
  { status: 'expired' },
];

function Downloads() {
  const [size, setSize] = useState<DownloadSize>('phone');

  return (
    <>
      {DOWNLOAD_STATES.map((state) => (
        <Block key={state.status} title={`Download all: ${state.status}`}>
          <div className="max-w-sm">
            <DownloadAll
              state={state}
              photoCount={237}
              size={size}
              onSizeChange={setSize}
              onStart={() => toast('ZIP requested (mock)')}
              onDownloadPart={() => toast.success('Download requested (mock)')}
              onReset={() => toast('Back to the choice of size (mock)')}
            />
          </div>
        </Block>
      ))}
    </>
  );
}

export function PhotosSection() {
  return (
    <Section title="Photos">
      <Gallery />
      <Downloads />
      <Selfie />
    </Section>
  );
}
