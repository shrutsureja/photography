import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { DownloadAll, type DownloadAllState } from '@/components/photo/download-all';

function renderState(state: DownloadAllState, onDownloadPart = vi.fn()) {
  render(
    <DownloadAll
      state={state}
      photoCount={37}
      size="phone"
      onSizeChange={vi.fn()}
      onStart={vi.fn()}
      onDownloadPart={onDownloadPart}
    />,
  );
  return onDownloadPart;
}

describe('DownloadAll', () => {
  it('offers phone size by default', () => {
    renderState({ status: 'idle' });

    expect(screen.getByRole('radio', { name: /Phone size/ }).getAttribute('aria-checked')).toBe('true');
    expect(screen.getByRole('button', { name: 'Download all 37 photos' })).toBeTruthy();
  });

  it('downloads the part that was tapped', async () => {
    const onDownloadPart = renderState({
      status: 'ready',
      parts: [
        { id: 'one', bytes: 40_000_000, photoCount: 20 },
        { id: 'two', bytes: 30_000_000, photoCount: 17 },
      ],
    });

    await userEvent.setup().click(screen.getByRole('button', { name: /Part 2/ }));

    expect(onDownloadPart).toHaveBeenCalledWith('two');
  });
});
