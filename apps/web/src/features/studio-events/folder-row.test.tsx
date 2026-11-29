import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { Folder } from '@/features/studio-api/types';
import { FolderRow } from '@/features/studio-events/folder-row';

const FOLDER: Folder = {
  id: 'folder',
  event_id: 'event',
  name: 'Family',
  visibility: 'private',
  photo_count: 118,
};

const fetchMock = vi.fn(async () => Response.json(FOLDER));

function show(folder: Folder) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ul>
        <FolderRow folder={folder} />
      </ul>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

const visibilitySwitch = () => screen.getByRole('switch', { name: /guests can see it/i });

describe('folder visibility', () => {
  beforeEach(() => {
    fetchMock.mockClear();
    vi.stubGlobal('fetch', fetchMock);
  });

  it('asks before making a folder public, and says how many photos open up', async () => {
    const user = show(FOLDER);

    await user.click(visibilitySwitch());

    expect(screen.getByRole('dialog', { name: /make “family” public/i })).toBeTruthy();
    expect(screen.getByRole('dialog').textContent).toContain('118 photos');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('changes nothing when cancelled', async () => {
    const user = show(FOLDER);

    await user.click(visibilitySwitch());
    await user.click(screen.getByRole('button', { name: 'Cancel' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(fetchMock).not.toHaveBeenCalled();
    expect(visibilitySwitch().getAttribute('aria-checked')).toBe('false');
  });

  it('makes it public only after the confirmation', async () => {
    const user = show(FOLDER);

    await user.click(visibilitySwitch());
    await user.click(screen.getByRole('button', { name: 'Make public' }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/folders/folder',
      expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ visibility: 'public' }) }),
    );
  });

  it('makes a folder private at once', async () => {
    const user = show({ ...FOLDER, visibility: 'public' });

    await user.click(visibilitySwitch());

    expect(screen.queryByRole('dialog')).toBeNull();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/folders/folder',
      expect.objectContaining({ body: JSON.stringify({ visibility: 'private' }) }),
    );
  });
});
