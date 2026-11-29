import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { MAX_BUSY_RETRIES, sendSelfie } from '@/features/search/send-selfie';
import { apiError, fakeApi, json, SLUG } from '@/test/guest';

const FOUND = { search_id: 'search', match_count: 3 };
const selfie = new Blob(['selfie'], { type: 'image/jpeg' });
const busy = () => apiError(503, 'busy', { 'Retry-After': '5' });

beforeEach(() => {
  vi.useFakeTimers();
  // No jitter, so the waits are exact.
  vi.spyOn(Math, 'random').mockReturnValue(0);
});
afterEach(() => vi.useRealTimers());

describe('sendSelfie', () => {
  it('waits as long as the server asks, then sends the selfie again', async () => {
    let tries = 0;
    const calls = fakeApi(() => (tries++ === 0 ? busy() : json(FOUND)));
    const waits: (number | null)[] = [];

    const result = sendSelfie(SLUG, selfie, new AbortController().signal, (left) => waits.push(left));
    await vi.advanceTimersByTimeAsync(4999);
    expect(calls).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);

    await expect(result).resolves.toEqual(FOUND);
    expect(calls).toHaveLength(2);
    expect(waits).toEqual([null, 5, 4, 3, 2, 1, null]);
  });

  it('gives up in the end', async () => {
    const calls = fakeApi(busy);

    const result = sendSelfie(SLUG, selfie, new AbortController().signal, () => {});
    const failed = expect(result).rejects.toMatchObject({ code: 'busy' });
    await vi.advanceTimersByTimeAsync(5000 * (MAX_BUSY_RETRIES + 1));

    await failed;
    expect(calls).toHaveLength(MAX_BUSY_RETRIES + 1);
  });

  it('sends nothing more once cancelled', async () => {
    const calls = fakeApi(busy);
    const controller = new AbortController();

    const result = sendSelfie(SLUG, selfie, controller.signal, () => {});
    const cancelled = expect(result).rejects.toMatchObject({ name: 'AbortError' });
    await vi.advanceTimersByTimeAsync(1500);
    controller.abort();
    await vi.advanceTimersByTimeAsync(20_000);

    await cancelled;
    expect(calls).toHaveLength(1);
  });

  it('does not retry a refused selfie', async () => {
    const calls = fakeApi(() => apiError(422, 'no_face'));

    await expect(
      sendSelfie(SLUG, selfie, new AbortController().signal, () => {}),
    ).rejects.toMatchObject({ code: 'no_face' });

    expect(calls).toHaveLength(1);
  });
});
