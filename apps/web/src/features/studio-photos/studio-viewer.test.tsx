import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { StudioPhoto } from '@/features/studio-api/types';
import { StudioViewer, viewablePhotos } from '@/features/studio-photos/studio-viewer';

function photo(id: string, ready: boolean): StudioPhoto {
  return {
    id,
    filename: `${id}.jpg`,
    folder_id: 'folder',
    status: ready ? 'ready' : 'processing',
    bytes_original: 1,
    error: null,
    face_count: null,
    taken_at: null,
    width: ready ? 4 : null,
    height: ready ? 3 : null,
    thumb_url: ready ? `/t/${id}` : null,
    preview_url: ready ? `/p/${id}` : null,
  };
}

const ITEMS = [photo('a', true), photo('b', false), photo('c', true)];

function open(openId: string | null, hasMore: boolean) {
  const loadMore = vi.fn();
  const viewer = { openId, open: vi.fn(), show: vi.fn(), close: vi.fn() };
  render(<StudioViewer items={ITEMS} viewer={viewer} hasMore={hasMore} loadMore={loadMore} />);
  return loadMore;
}

describe('StudioViewer', () => {
  it('leaves out photos that are not ready', () => {
    expect(viewablePhotos(ITEMS).map((item) => item.id)).toEqual(['a', 'c']);
  });

  it('opens the photo named in the URL and counts only the ones it can show', async () => {
    open('c', false);
    expect(await screen.findByText('2 of 2')).toBeTruthy();
  });

  it('loads the next page when the open photo is near the end', () => {
    expect(open('c', true)).toHaveBeenCalled();
  });

  it('asks for nothing while no photo is open', () => {
    expect(open(null, true)).not.toHaveBeenCalled();
  });
});
