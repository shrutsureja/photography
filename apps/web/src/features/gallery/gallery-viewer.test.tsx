import { describe, expect, it, vi } from 'vitest';

import { GalleryViewer } from '@/features/gallery/gallery-viewer';
import { renderGuest, SLUG } from '@/test/guest';

const PHOTOS = [{ id: 'first', width: 4, height: 3, thumb_url: '/t', preview_url: '/p' }];

function open(openId: string | null, hasMore: boolean) {
  const loadMore = vi.fn();
  const viewer = { openId, open: vi.fn(), show: vi.fn(), close: vi.fn() };
  renderGuest(
    <GalleryViewer
      slug={SLUG}
      photos={PHOTOS}
      viewer={viewer}
      hasMore={hasMore}
      loadMore={loadMore}
    />,
  );
  return loadMore;
}

describe('GalleryViewer', () => {
  it('loads further pages for an open photo that is not loaded yet', () => {
    expect(open('from-page-two', true)).toHaveBeenCalledOnce();
  });

  it('asks for nothing once there are no more pages', () => {
    expect(open('gone', false)).not.toHaveBeenCalled();
  });

  it('asks for nothing while no photo is open', () => {
    expect(open(null, true)).not.toHaveBeenCalled();
  });
});
