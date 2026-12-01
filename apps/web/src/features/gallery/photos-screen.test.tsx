import { screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { guestKeys } from '@/features/events/api';
import { PhotosScreen } from '@/features/gallery/photos-screen';
import { apiError, fakeApi, json, renderGuest, SESSION, SLUG } from '@/test/guest';

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock('next/navigation', () => ({
  useRouter: () => router,
  usePathname: () => `/e/${SLUG}/photos`,
  useSearchParams: () => new URLSearchParams('tab=all'),
}));

const NO_PHOTOS = { items: [], next_cursor: null, total: 0 };

beforeEach(() => router.replace.mockClear());

describe('photos screen with ?tab=all', () => {
  it('neither shows nor asks for all photos when the guest may not browse', async () => {
    const calls = fakeApi(() => json(SESSION));

    renderGuest(<PhotosScreen />, { browse_public: false });

    expect(await screen.findByText('Find the photos you are in')).toBeTruthy();
    expect(screen.queryByRole('tab', { name: 'All photos' })).toBeNull();
    expect(calls.map((call) => call.path)).toEqual(['/session']);
  });

  it('shows all photos to an unlocked guest even with browsing off', async () => {
    fakeApi((call) =>
      call.path === '/session' ? json({ ...SESSION, unlocked: true }) : json(NO_PHOTOS),
    );

    renderGuest(<PhotosScreen />, { browse_public: false });

    expect(await screen.findByRole('tab', { name: 'All photos' })).toBeTruthy();
  });

  it('drops the photos and asks the guest to enter again when the session ends', async () => {
    let ended = false;
    fakeApi((call) => {
      if (ended) return apiError(401, 'unauthorized');
      return call.path === '/session' ? json(SESSION) : json(NO_PHOTOS);
    });
    const { client } = renderGuest(<PhotosScreen />);
    expect(await screen.findByText('Photos are on the way')).toBeTruthy();

    ended = true;
    await client.refetchQueries({ queryKey: guestKeys.browse(SLUG) });


    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith(`/e/${SLUG}/enter?next=all&expired=1`),
    );
    expect(client.getQueriesData({ queryKey: guestKeys.photos(SLUG) })).toEqual([]);
  });
});
