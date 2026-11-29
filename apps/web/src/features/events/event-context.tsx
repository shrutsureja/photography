'use client';

import { createContext, useContext } from 'react';

import type { PublicEvent } from '@/features/events/api';
import type { EventTheme } from '@/styles/themes/registry';

export interface GuestEvent {
  slug: string;
  event: PublicEvent;
  theme: EventTheme;
}

export const GuestEventContext = createContext<GuestEvent | null>(null);

/** The event of the page. Screens render only inside the shell, which has loaded it. */
export function useGuestEvent(): GuestEvent {
  const value = useContext(GuestEventContext);
  if (!value) throw new Error('useGuestEvent needs the guest shell above it');
  return value;
}
