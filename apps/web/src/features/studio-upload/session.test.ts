import { describe, expect, it, vi } from 'vitest';

import type { CompletedUpload, UploadFile, UploadTicket } from '@/features/studio-api/types';
import { readSelection } from '@/features/studio-upload/files';
import { PutError } from '@/features/studio-upload/put-file';
import { type UploadDeps, UploadSession, UPLOAD_LIMITS } from '@/features/studio-upload/session';
import { ApiError } from '@/lib/api/client';

const TARGET = { eventId: 'event', folderId: 'folder', folderName: 'Ceremony' };

function files(count: number) {
  const chosen = Array.from(
    { length: count },
    (_, index) => new File([`photo ${index}`], `IMG_${index}.jpg`, { type: 'image/jpeg' }),
  );
  return readSelection(chosen).accepted;
}

/** The API and bucket as the contract describes them, in memory. The checksum is the file name. */
function server() {
  const photos = new Map<string, { sha256: string; stored: boolean; accepted: boolean }>();
  const put = vi.fn(async (target: { url: string }) => {
    const photo = photos.get(target.url);
    if (photo) photo.stored = true;
  });
  const register = vi.fn(async (_folder: string, batch: UploadFile[]): Promise<UploadTicket[]> =>
    batch.map(({ sha256 }) => {
      const id = `id-${sha256}`;
      const existing = photos.get(id);
      if (existing?.accepted) {
        return { photo_id: id, action: 'duplicate', put_url: null, headers: {} };
      }
      photos.set(id, existing ?? { sha256, stored: false, accepted: false });
      return { photo_id: id, action: existing ? 'resume' : 'upload', put_url: id, headers: {} };
    }),
  );
  const complete = vi.fn(async (ids: string[]): Promise<CompletedUpload[]> =>
    ids.map((id) => {
      const photo = photos.get(id);
      if (photo?.stored) photo.accepted = true;
      return { photo_id: id, status: photo?.accepted ? 'uploaded' : 'pending_upload' };
    }),
  );
  const deps: UploadDeps = {
    hash: async (file) => file.name,
    register,
    complete,
    put,
    wait: async () => {},
    online: async () => {},
    now: () => Date.now(),
  };
  return { photos, deps, put, register, complete };
}

function start(deps: UploadDeps, count: number) {
  const session = new UploadSession(TARGET, deps);
  session.add(files(count));
  return session;
}

async function until(session: UploadSession, phase: string) {
  await vi.waitFor(() => expect(session.getSnapshot().phase).toBe(phase), { timeout: 5000 });
  return session.getSnapshot();
}

describe('resuming by choosing the same files again', () => {
  it('skips accepted files and sends only what is missing', async () => {
    const api = server();
    api.photos.set('id-IMG_0.jpg', { sha256: 'IMG_0.jpg', stored: true, accepted: true });
    api.photos.set('id-IMG_1.jpg', { sha256: 'IMG_1.jpg', stored: false, accepted: false });

    const snapshot = await until(start(api.deps, 3), 'finished');

    expect(snapshot.counts).toMatchObject({ duplicate: 1, done: 2, failed: 0 });
    expect(api.put.mock.calls.map(([target]) => target.url).sort()).toEqual([
      'id-IMG_1.jpg',
      'id-IMG_2.jpg',
    ]);
    expect([...api.photos.values()].every((photo) => photo.accepted)).toBe(true);
  });

  it('registers and reports in batches of at most 100, four uploads at a time', async () => {
    const api = server();
    let open = 0;
    let most = 0;
    const put = api.deps.put;
    api.deps.put = async (...args) => {
      most = Math.max(most, (open += 1));
      await Promise.resolve();
      await put(...args);
      open -= 1;
    };

    const snapshot = await until(start(api.deps, 250), 'finished');

    expect(snapshot.counts.done).toBe(250);
    expect(api.register.mock.calls.map(([, batch]) => batch.length)).toEqual([100, 100, 50]);
    expect(api.complete.mock.calls.every(([ids]) => ids.length <= 100)).toBe(true);
    expect(most).toBe(UPLOAD_LIMITS.concurrency);
  });
});

describe('cancelling', () => {
  it('reports every file that arrived, at most 100 to a request', async () => {
    const api = server();
    const complete = api.deps.complete;
    const reported: string[][] = [];
    api.deps.complete = (ids) => {
      reported.push(ids);
      // The first report hangs, so arrived files pile up behind it.
      return reported.length === 1 ? new Promise(() => {}) : complete(ids);
    };
    const session = start(api.deps, 250);
    await vi.waitFor(() => expect(session.getSnapshot().counts.confirming).toBe(250));

    session.cancel();

    expect(reported.every((ids) => ids.length <= UPLOAD_LIMITS.registerBatch)).toBe(true);
    expect(new Set(reported.flat()).size).toBe(250);
  });
});

describe('upload retries', () => {
  it('tries a file 1 + 3 times, shows it as failed, and a retry sends it', async () => {
    const api = server();
    const put = api.deps.put;
    let broken = true;
    api.deps.put = vi.fn<UploadDeps['put']>(async (...args) => {
      if (broken && args[0].url === 'id-IMG_1.jpg') throw new PutError(0);
      await put(...args);
    });
    const session = start(api.deps, 3);

    const failed = await until(session, 'finished');
    expect(failed.counts).toMatchObject({ done: 2, failed: 1 });
    expect(failed.failures[0]).toMatchObject({ name: 'IMG_1.jpg' });
    expect(api.deps.put).toHaveBeenCalledTimes(2 + 1 + UPLOAD_LIMITS.retries);

    broken = false;
    session.retry();
    expect((await until(session, 'finished')).counts).toMatchObject({ done: 3, failed: 0 });
  });

  it('asks for a new URL when storage refuses an expired one', async () => {
    const api = server();
    const put = api.deps.put;
    let refused = false;
    api.deps.put = async (...args) => {
      if (!refused) {
        refused = true;
        throw new PutError(403);
      }
      await put(...args);
    };

    const snapshot = await until(start(api.deps, 1), 'finished');

    expect(snapshot.counts.done).toBe(1);
    expect(api.register).toHaveBeenCalledTimes(2);
  });

  it('marks a file failed when the bucket never received it', async () => {
    const api = server();
    api.deps.put = async () => {};

    const snapshot = await until(start(api.deps, 1), 'finished');

    expect(snapshot.counts).toMatchObject({ done: 0, failed: 1 });
  });

  it('pauses instead of failing every file when the connection stays down', async () => {
    const api = server();
    const put = api.deps.put;
    let down = true;
    api.deps.put = async (...args) => {
      if (down) throw new PutError(0);
      await put(...args);
    };
    const session = start(api.deps, 40);

    const paused = await until(session, 'paused');
    expect(paused.counts.failed).toBeLessThan(40);

    down = false;
    session.resume();
    expect((await until(session, 'finished')).counts).toMatchObject({ done: 40, failed: 0 });
  });

  it('keeps uploaded files to report after signing in again', async () => {
    const api = server();
    const complete = api.deps.complete;
    let signedIn = false;
    api.deps.complete = async (ids) => {
      if (!signedIn) throw new ApiError(401, 'unauthorized', 'Sign in.');
      return complete(ids);
    };
    const session = start(api.deps, 2);
    await until(session, 'paused');

    signedIn = true;
    session.resume();

    expect((await until(session, 'finished')).counts.done).toBe(2);
    expect(api.put).toHaveBeenCalledTimes(2);
  });
});
