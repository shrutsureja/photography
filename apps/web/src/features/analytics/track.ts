/** The only things the browser reports (docs/features/analytics.md). */
import { ApiError, apiRequest } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';

export type BrowserEvent =
  | components['schemas']['LinkOpened']
  | components['schemas']['SelfieOpened']
  | components['schemas']['PhotoViewed'];

/** Fire and forget: statistics must never get in a guest's way. */
export function track(slug: string, event: BrowserEvent): void {
  apiRequest(`/public/events/${encodeURIComponent(slug)}/track`, {
    method: 'POST',
    json: event,
  }).catch((error: unknown) => {
    // The slug is a share token, so only the event name and error code are logged.
    console.warn('tracking failed', event.name, error instanceof ApiError ? error.code : 'unknown');
  });
}
