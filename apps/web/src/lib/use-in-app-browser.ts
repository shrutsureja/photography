'use client';

import { useSyncExternalStore } from 'react';

import { isInAppBrowser } from '@/lib/in-app-browser';

const noSubscription = () => () => {};

/** False on the server, which cannot know. */
export function useInAppBrowser(): boolean {
  return useSyncExternalStore(
    noSubscription,
    () => isInAppBrowser(navigator.userAgent),
    () => false,
  );
}
