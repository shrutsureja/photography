/** Helpers for screen tests: a fake API behind `fetch`, and the providers a guest screen needs. */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactNode } from 'react';
import { vi } from 'vitest';

import { type GuestEvent, GuestEventContext } from '@/features/events/event-context';
import type { PublicEvent } from '@/features/events/api';
import type { GuestSession } from '@/features/guests/api';
import { resolveTheme } from '@/styles/themes/registry';

export const SLUG = 'sample-event';

export const EVENT: PublicEvent = {
  name: 'Sample Wedding',
  event_date: '2026-12-01',
  cover_url: null,
  photo_count: 12,
  browse_public: true,
  consent_version: '2026-11-29',
  theme: 'classic',
};

export const SESSION: GuestSession = {
  guest_name: 'Asha',
  consented: true,
  unlocked: false,
  event_slug: SLUG,
  last_search_id: null,
};

export function json(body: unknown, status = 200, headers: HeadersInit = {}): Response {
  return new Response(JSON.stringify(body), { status, headers });
}

export function apiError(status: number, code: string, headers: HeadersInit = {}): Response {
  return json({ error: { code, message: code, details: {} } }, status, headers);
}

export interface Call {
  method: string;
  /** Without the `/api/v1/public/events/<slug>` prefix. */
  path: string;
  body: unknown;
}

/** Answers every request from `answer` and remembers what was asked. */
export function fakeApi(answer: (call: Call) => Response): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', async (input: string, init: RequestInit = {}) => {
    const call: Call = {
      method: init.method ?? 'GET',
      path: input.replace(`/api/v1/public/events/${SLUG}`, ''),
      body: typeof init.body === 'string' ? JSON.parse(init.body) : init.body,
    };
    calls.push(call);
    return answer(call);
  });
  return calls;
}

export function renderGuest(screen: ReactNode, event: Partial<PublicEvent> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const value: GuestEvent = {
    slug: SLUG,
    event: { ...EVENT, ...event },
    theme: resolveTheme(event.theme ?? EVENT.theme),
  };
  const view = render(
    <QueryClientProvider client={client}>
      <GuestEventContext value={value}>{screen}</GuestEventContext>
    </QueryClientProvider>,
  );
  return { ...view, client };
}
