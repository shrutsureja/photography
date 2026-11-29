import type { Page } from '@/features/studio-api/types';
import { apiRequest } from '@/lib/api/client';

const MAX_PAGE_SIZE = 200;

/** For lists that stay short (events, folders): follow the cursor to the end. */
export async function fetchAllPages<T>(path: `/${string}`, signal?: AbortSignal): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: String(MAX_PAGE_SIZE) });
    if (cursor) query.set('cursor', cursor);
    const page: Page<T> = await apiRequest<Page<T>>(`${path}?${query}`, { signal });
    items.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return items;
}
