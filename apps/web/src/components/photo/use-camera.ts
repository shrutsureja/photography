'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

export type CameraProblem = 'denied' | 'unavailable';

export type CameraState =
  | { kind: 'off' }
  | { kind: 'starting' }
  | { kind: 'live'; stream: MediaStream }
  | { kind: 'failed'; problem: CameraProblem };

const DENIED_ERRORS = new Set(['NotAllowedError', 'SecurityError']);

export function isCameraSupported(): boolean {
  return typeof navigator !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia);
}

function stopTracks(stream: MediaStream): void {
  stream.getTracks().forEach((track) => track.stop());
}

/** Front camera. The camera is released on stop and on unmount, even if permission arrives late. */
export function useCamera() {
  const [state, setState] = useState<CameraState>({ kind: 'off' });
  const streamRef = useRef<MediaStream | null>(null);
  // Bumped by every stop, so an older permission request knows it is no longer wanted.
  const requestRef = useRef(0);

  const release = useCallback(() => {
    requestRef.current += 1;
    if (streamRef.current) stopTracks(streamRef.current);
    streamRef.current = null;
  }, []);

  const stop = useCallback(() => {
    release();
    setState({ kind: 'off' });
  }, [release]);

  const fail = useCallback(
    (problem: CameraProblem) => {
      release();
      setState({ kind: 'failed', problem });
    },
    [release],
  );

  const start = useCallback(async () => {
    release();
    const request = requestRef.current;
    if (!isCameraSupported()) {
      setState({ kind: 'failed', problem: 'unavailable' });
      return;
    }
    setState({ kind: 'starting' });
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 1280 } },
        audio: false,
      });
      if (request !== requestRef.current) {
        stopTracks(stream);
        return;
      }
      streamRef.current = stream;
      setState({ kind: 'live', stream });
    } catch (error) {
      if (request !== requestRef.current) return;
      const denied = error instanceof DOMException && DENIED_ERRORS.has(error.name);
      setState({ kind: 'failed', problem: denied ? 'denied' : 'unavailable' });
    }
  }, [release]);

  useEffect(() => release, [release]);

  return { state, start, stop, fail };
}
