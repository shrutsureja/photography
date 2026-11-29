/**
 * The title and description WhatsApp shows for a shared link. Runs on the server only, the one
 * place the web app reads the API from there (.claude/rules/frontend.md).
 */
import type { Metadata } from 'next';

import type { PublicEvent } from '@/features/events/api';
import { formatEventDate } from '@/lib/format';

const DEFAULT_API_URL = 'http://localhost:8000';
const TIMEOUT_MS = 3000;

const FALLBACK: Metadata = {
  title: 'Event photos',
  description: 'Find your photos with a selfie.',
};

export function previewOf(event: PublicEvent): Metadata {
  const title = event.name;
  const description = `${formatEventDate(event.event_date)}. Take one selfie and see every photo you are in.`;
  const images = event.cover_url ? [event.cover_url] : undefined;
  return {
    title,
    description,
    openGraph: { type: 'website', title, description, images },
  };
}

export async function linkPreview(slug: string): Promise<Metadata> {
  const api = process.env.API_PROXY_URL || DEFAULT_API_URL;
  try {
    const response = await fetch(`${api}/api/v1/public/events/${encodeURIComponent(slug)}`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (response.status === 404) return FALLBACK;
    if (!response.ok) {
      console.warn('link preview: the API answered', response.status);
      return FALLBACK;
    }
    // The API boundary: the body is the contract's PublicEvent.
    return previewOf((await response.json()) as PublicEvent);
  } catch (error) {
    // Only the error's name: its message can hold the URL, which carries the share token.
    console.warn('link preview: lookup failed', error instanceof Error ? error.name : 'unknown');
    return FALLBACK;
  }
}
