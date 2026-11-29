'use client';

import { useSearchParams } from 'next/navigation';
import { useRef } from 'react';

const PARAM = 'photo';

function urlWith(photoId: string | null): string {
  const url = new URL(window.location.href);
  if (photoId) url.searchParams.set(PARAM, photoId);
  else url.searchParams.delete(PARAM);
  return `${url.pathname}${url.search}`;
}

/** The open photo lives in the URL, so the phone's back button closes the viewer. */
export function useOpenPhoto() {
  const openId = useSearchParams().get(PARAM);
  // Whether the entry before this one is the gallery, so closing can go back to it.
  const pushed = useRef(false);

  return {
    openId,
    open(photoId: string): void {
      pushed.current = true;
      window.history.pushState(null, '', urlWith(photoId));
    },
    show(photoId: string): void {
      window.history.replaceState(null, '', urlWith(photoId));
    },
    close(): void {
      if (pushed.current) {
        pushed.current = false;
        window.history.back();
        return;
      }
      window.history.replaceState(null, '', urlWith(null));
    },
  };
}
