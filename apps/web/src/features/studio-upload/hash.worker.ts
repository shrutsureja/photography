import type { HashReply, HashRequest } from '@/features/studio-upload/hash-protocol';

function toHex(digest: ArrayBuffer): string {
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

async function hash({ id, file }: HashRequest): Promise<HashReply> {
  try {
    const bytes = await file.arrayBuffer();
    return { id, sha256: toHex(await crypto.subtle.digest('SHA-256', bytes)) };
  } catch {
    // The page reports it against the file: it was moved, or the disk could not be read.
    return { id, sha256: null };
  }
}

self.addEventListener('message', (event: MessageEvent<HashRequest>) => {
  void hash(event.data).then((reply) => self.postMessage(reply));
});
