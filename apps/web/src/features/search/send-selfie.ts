/** Sending a selfie, waiting when the server is busy. */
import { eventPath } from '@/features/events/api';
import { apiRequest, isApiError } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';

export type SearchResult = components['schemas']['SearchResult'];

export const MAX_BUSY_RETRIES = 12;
const DEFAULT_RETRY_SECONDS = 5;
const MAX_RETRY_SECONDS = 30;
/** Spreads out guests who were all refused at the same moment. */
const MAX_JITTER_SECONDS = 3;

function aborted(signal: AbortSignal): DOMException {
  return signal.reason instanceof DOMException
    ? signal.reason
    : new DOMException('Search cancelled', 'AbortError');
}

/** Counts down one second at a time, so the screen can show how long is left. */
async function countdown(
  seconds: number,
  signal: AbortSignal,
  onTick: (secondsLeft: number) => void,
): Promise<void> {
  for (let left = seconds; left > 0; left -= 1) {
    if (signal.aborted) throw aborted(signal);
    onTick(left);
    await new Promise<void>((resolve) => {
      const timer = setTimeout(done, 1000);
      function done(): void {
        clearTimeout(timer);
        signal.removeEventListener('abort', done);
        resolve();
      }
      signal.addEventListener('abort', done);
    });
  }
  if (signal.aborted) throw aborted(signal);
}

export async function sendSelfie(
  slug: string,
  selfie: Blob,
  signal: AbortSignal,
  /** Seconds until the next try, or null while a try is on its way. */
  onWait: (secondsLeft: number | null) => void,
): Promise<SearchResult> {
  for (let attempt = 0; ; attempt += 1) {
    const form = new FormData();
    form.append('selfie', selfie, 'selfie.jpg');
    try {
      onWait(null);
      return await apiRequest<SearchResult>(`${eventPath(slug)}/searches`, {
        method: 'POST',
        form,
        signal,
      });
    } catch (error) {
      if (!isApiError(error, 503, 'busy') || attempt >= MAX_BUSY_RETRIES) throw error;
      const asked = Math.min(error.retryAfterSeconds ?? DEFAULT_RETRY_SECONDS, MAX_RETRY_SECONDS);
      const jitter = Math.floor(Math.random() * (MAX_JITTER_SECONDS + 1));
      await countdown(Math.max(asked, 1) + jitter, signal, onWait);
    }
  }
}
