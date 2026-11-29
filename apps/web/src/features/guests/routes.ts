/** The guest app's screens, in the order a guest meets them. */
export type GalleryTab = 'mine' | 'all';

export function guestRoutes(slug: string) {
  const root = `/e/${encodeURIComponent(slug)}`;
  return {
    landing: root,
    selfie: `${root}/selfie`,
    /** `next` sends the guest to all photos after entering; `expired` explains why they are back. */
    enter(next?: GalleryTab, expired = false): string {
      const query = new URLSearchParams();
      if (next === 'all') query.set('next', 'all');
      if (expired) query.set('expired', '1');
      return query.size ? `${root}/enter?${query}` : `${root}/enter`;
    },
    photos(tab: GalleryTab = 'mine'): string {
      return tab === 'all' ? `${root}/photos?tab=all` : `${root}/photos`;
    },
  };
}
