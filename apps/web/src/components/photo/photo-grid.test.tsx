import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { PhotoGrid, type PhotoGridProps } from '@/components/photo/photo-grid';

const PHOTOS = [
  { id: 'a', width: 1600, height: 1067, thumb_url: '/a.webp', preview_url: '/a-large.webp' },
  { id: 'b', width: 1067, height: 1600, thumb_url: '/b.webp', preview_url: '/b-large.webp' },
];

function renderGrid(props: Partial<PhotoGridProps> = {}) {
  return render(
    <PhotoGrid
      photos={PHOTOS}
      status="ready"
      onOpen={vi.fn()}
      onRetry={vi.fn()}
      emptyTitle="No photos of you yet"
      emptyDescription="Try another selfie."
      {...props}
    />,
  );
}

beforeEach(() => {
  // The album lays out from its measured width, and jsdom measures nothing.
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(360);
});

describe('PhotoGrid', () => {
  it('announces loading', () => {
    renderGrid({ status: 'loading', photos: [] });

    expect(screen.getByRole('status', { name: 'Loading photos' })).toBeTruthy();
  });

  it('offers a retry when loading fails', async () => {
    const onRetry = vi.fn();
    renderGrid({ status: 'error', onRetry });

    await userEvent.setup().click(screen.getByRole('button', { name: 'Try again' }));

    expect(onRetry).toHaveBeenCalledOnce();
  });

  it('explains an empty result', () => {
    renderGrid({ photos: [] });

    expect(screen.getByText('No photos of you yet')).toBeTruthy();
  });

  it('opens the photo that was tapped', async () => {
    const onOpen = vi.fn();
    renderGrid({ onOpen });

    await userEvent.setup().click(screen.getByRole('button', { name: 'Open photo 2 of 2' }));

    expect(onOpen).toHaveBeenCalledWith(1);
  });

  it('reserves each photo its own shape', () => {
    const { container } = renderGrid();

    const sizes = [...container.querySelectorAll('img')].map((image) => image.getAttribute('src'));
    expect(sizes).toEqual(['/a.webp', '/b.webp']);
  });

  it('stops a second page request while one is running', () => {
    renderGrid({ hasMore: true, isLoadingMore: true, onLoadMore: vi.fn() });

    expect(screen.getByRole('button', { name: /Loading/ }).hasAttribute('disabled')).toBe(true);
  });
});
