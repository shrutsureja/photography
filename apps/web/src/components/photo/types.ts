import type { components } from '@/lib/api/schema';

/** The fields of the API's `Photo` that grid and viewer need, so an API item passes in as it is. */
export type GalleryPhoto = Pick<
  components['schemas']['Photo'],
  'id' | 'width' | 'height' | 'thumb_url' | 'preview_url'
>;
