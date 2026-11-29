'use client';

import { useQueryClient } from '@tanstack/react-query';
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  useSyncExternalStore,
} from 'react';

import type { CompletedUpload, UploadTicket } from '@/features/studio-api/types';
import { refreshEvent } from '@/features/studio-events/queries';
import type { SelectedFile } from '@/features/studio-upload/files';
import { createHasher } from '@/features/studio-upload/hasher';
import { putFile } from '@/features/studio-upload/put-file';
import {
  type UploadDeps,
  UploadSession,
  type UploadSnapshot,
  type UploadTarget,
} from '@/features/studio-upload/session';
import { apiRequest } from '@/lib/api/client';

function whenOnline(): Promise<void> {
  if (navigator.onLine) return Promise.resolve();
  return new Promise((resolve) => window.addEventListener('online', () => resolve(), { once: true }));
}

function browserDeps(): UploadDeps {
  return {
    hash: createHasher().hash,
    register: (folderId, files) =>
      apiRequest<UploadTicket[]>(`/folders/${folderId}/uploads`, {
        method: 'POST',
        json: { files },
      }),
    complete: (photoIds) =>
      apiRequest<CompletedUpload[]>('/uploads/complete', {
        method: 'POST',
        json: { photo_ids: photoIds },
      }),
    put: putFile,
    wait: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
    online: whenOnline,
    now: () => Date.now(),
  };
}

/** Files are still to be sent: leaving now would stop them. */
export function isUnfinished(snapshot: UploadSnapshot | null): boolean {
  return snapshot?.phase === 'running' || snapshot?.phase === 'paused';
}

interface UploadContextValue {
  session: UploadSession | null;
  snapshot: UploadSnapshot | null;
  /** False when an upload into another folder is still going. */
  start: (target: UploadTarget, files: SelectedFile[]) => boolean;
  /** Cancels what is left and forgets the upload. */
  discard: () => void;
}

const UploadContext = createContext<UploadContextValue | null>(null);

export function useUpload(): UploadContextValue {
  const value = useContext(UploadContext);
  if (!value) throw new Error('useUpload needs an UploadProvider above it');
  return value;
}

const noSubscription = () => () => {};
const noSnapshot = () => null;

/**
 * Holds the upload above the studio's screens, so it carries on while the photographer looks at
 * other pages, and warns before the tab is closed.
 */
export function UploadProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<UploadSession | null>(null);
  // Made once: it owns the hashing worker, which every upload shares.
  const [deps] = useState(browserDeps);
  const snapshot = useSyncExternalStore(
    session?.subscribe ?? noSubscription,
    session?.getSnapshot ?? noSnapshot,
    noSnapshot,
  );
  const unfinished = isUnfinished(snapshot);
  const finishedEvent = snapshot && !unfinished ? snapshot.eventId : null;

  useEffect(() => {
    if (finishedEvent) refreshEvent(queryClient, finishedEvent);
  }, [finishedEvent, queryClient]);

  useEffect(() => {
    if (!unfinished) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [unfinished]);

  const start = useCallback(
    (target: UploadTarget, files: SelectedFile[]): boolean => {
      if (session && isUnfinished(session.getSnapshot())) {
        if (session.target.folderId !== target.folderId) return false;
        session.add(files);
        session.resume();
        return true;
      }
      // A finished upload starts afresh: the server says which files it already has.
      const next = new UploadSession(target, deps);
      next.add(files);
      setSession(next);
      return true;
    },
    [session, deps],
  );

  const discard = useCallback(() => {
    session?.cancel();
    setSession(null);
  }, [session]);

  const value = useMemo(
    () => ({ session, snapshot, start, discard }),
    [session, snapshot, start, discard],
  );
  return <UploadContext value={value}>{children}</UploadContext>;
}
