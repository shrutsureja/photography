import type { HashReply, HashRequest } from '@/features/studio-upload/hash-protocol';

export interface Hasher {
  hash: (file: File) => Promise<string>;
}

interface Waiting {
  resolve: (sha256: string) => void;
  reject: (error: Error) => void;
}

/**
 * SHA-256 in a Web Worker, so the page stays responsive. The caller asks for one file at a time,
 * which keeps one file in memory. Needs HTTPS or localhost (Web Crypto).
 */
export function createHasher(): Hasher {
  let worker: Worker | null = null;
  let nextId = 0;
  const waiting = new Map<number, Waiting>();

  function start(): Worker {
    const started = new Worker(new URL('./hash.worker.ts', import.meta.url), { type: 'module' });
    started.addEventListener('message', ({ data }: MessageEvent<HashReply>) => {
      const request = waiting.get(data.id);
      waiting.delete(data.id);
      if (!request) return;
      if (data.sha256 === null) request.reject(new Error('The file could not be read'));
      else request.resolve(data.sha256);
    });
    started.addEventListener('error', () => {
      // A dead worker answers nothing: fail what it held and start a new one next time.
      for (const request of waiting.values()) request.reject(new Error('The file check stopped'));
      waiting.clear();
      started.terminate();
      worker = null;
    });
    return started;
  }

  return {
    hash: (file) =>
      new Promise((resolve, reject) => {
        worker ??= start();
        nextId += 1;
        waiting.set(nextId, { resolve, reject });
        const request: HashRequest = { id: nextId, file };
        worker.postMessage(request);
      }),
  };
}
