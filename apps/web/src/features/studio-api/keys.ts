import type { PhotoStatus } from '@/features/studio-api/types';

export interface PhotoFilter {
  folderId: string | null;
  status: PhotoStatus | null;
}

/** Everything under `event(id)` is refetched together after a change to that event. */
export const studioKeys = {
  me: ['studio', 'me'] as const,
  events: ['studio', 'events'] as const,
  event: (eventId: string) => ['studio', 'event', eventId] as const,
  folders: (eventId: string) => ['studio', 'event', eventId, 'folders'] as const,
  progress: (eventId: string) => ['studio', 'event', eventId, 'progress'] as const,
  allPhotos: (eventId: string) => ['studio', 'event', eventId, 'photos'] as const,
  photos: (eventId: string, filter: PhotoFilter) =>
    ['studio', 'event', eventId, 'photos', filter] as const,
  stats: (eventId: string) => ['studio', 'event', eventId, 'stats'] as const,
  ops: ['studio', 'ops'] as const,
};
