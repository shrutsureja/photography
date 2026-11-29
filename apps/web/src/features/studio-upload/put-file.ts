/** A connection that moves nothing for this long is dead: drop it and try again. */
const STALL_TIMEOUT_MS = 90_000;

export class PutError extends Error {
  constructor(
    /** 0 when there was no answer from storage. */
    readonly status: number,
  ) {
    super(`Upload failed with status ${status}`);
    this.name = 'PutError';
  }
}

export interface PutTarget {
  url: string;
  headers: Record<string, string>;
}

/**
 * Sends one file straight to the bucket with its presigned URL: the one request that does not go
 * to our API. The browser streams the file from disk. XHR, because fetch reports no upload progress.
 */
export function putFile(
  { url, headers }: PutTarget,
  file: Blob,
  onProgress: (sentBytes: number) => void,
  signal: AbortSignal,
): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new PutError(0));
      return;
    }
    const request = new XMLHttpRequest();
    let stall: ReturnType<typeof setTimeout> | undefined;
    const abort = () => request.abort();
    const watch = () => {
      clearTimeout(stall);
      stall = setTimeout(abort, STALL_TIMEOUT_MS);
    };
    request.upload.addEventListener('progress', (event) => {
      watch();
      onProgress(event.loaded);
    });
    request.addEventListener('load', () => {
      if (request.status >= 200 && request.status < 300) resolve();
      else reject(new PutError(request.status));
    });
    request.addEventListener('error', () => reject(new PutError(0)));
    request.addEventListener('abort', () => reject(new PutError(0)));
    request.addEventListener('loadend', () => {
      clearTimeout(stall);
      signal.removeEventListener('abort', abort);
    });
    signal.addEventListener('abort', abort, { once: true });
    request.open('PUT', url);
    for (const [name, value] of Object.entries(headers)) request.setRequestHeader(name, value);
    watch();
    request.send(file);
  });
}
