import type { HashReply, HashRequest } from '@/features/studio-upload/hash-protocol';

function toHex(digest: ArrayBuffer): string {
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/**
 * Gives the file's memory back at once. Left to the garbage collector, a few thousand large files
 * pile up to gigabytes before it runs. Older browsers have no `transfer` and wait for the collector.
 */
function release(buffer: ArrayBuffer & { transfer?: (length: number) => ArrayBuffer }): void {
  buffer.transfer?.(0);
}

async function hash({ id, file }: HashRequest): Promise<HashReply> {
  try {
    const bytes = await file.arrayBuffer();
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    release(bytes);
    return { id, sha256: toHex(digest) };
  } catch {
    // The page reports it against the file: it was moved, or the disk could not be read.
    return { id, sha256: null };
  }
}

self.addEventListener('message', (event: MessageEvent<HashRequest>) => {
  void hash(event.data).then((reply) => self.postMessage(reply));
});
