import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { SELFIE_MAX_BYTES, SelfieCapture } from '@/components/photo/selfie-capture';

function stubCamera(getUserMedia: () => Promise<MediaStream>): void {
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: { getUserMedia },
  });
}

function photo(type = 'image/jpeg', bytes = 10): File {
  return new File([new Uint8Array(bytes)], 'selfie', { type });
}

beforeEach(() => {
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: undefined });
  // jsdom has no object URLs and does not play media.
  URL.createObjectURL = vi.fn(() => 'blob:selfie');
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
});

describe('SelfieCapture', () => {
  it('opens the phone camera picker when there is no live camera', async () => {
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);
    const input = screen.getByLabelText<HTMLInputElement>('Take a photo with the phone camera');
    const click = vi.spyOn(input, 'click');

    await user.click(screen.getByRole('button', { name: 'Take selfie' }));

    expect(click).toHaveBeenCalledOnce();
    expect(input.getAttribute('capture')).toBe('user');
  });

  it('explains a blocked camera and offers both fallbacks', async () => {
    stubCamera(() => Promise.reject(new DOMException('no', 'NotAllowedError')));
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: 'Take selfie' }));

    expect(await screen.findByText('The camera is blocked')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Use phone camera' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Choose a photo instead' })).toBeTruthy();
  });

  it('releases the camera when it leaves the screen', async () => {
    const stop = vi.fn();
    // Only getTracks is used, so a partial stream is enough.
    stubCamera(() => Promise.resolve({ getTracks: () => [{ stop }] } as unknown as MediaStream));
    const user = userEvent.setup();
    const view = render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: 'Take selfie' }));
    expect(await screen.findByLabelText('Camera preview')).toBeTruthy();
    view.unmount();

    expect(stop).toHaveBeenCalledOnce();
  });

  it('keeps the camera when the browser only interrupts a play request', async () => {
    stubCamera(() =>
      Promise.resolve({ getTracks: () => [{ stop: vi.fn() }] } as unknown as MediaStream),
    );
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockRejectedValue(
      new DOMException('interrupted by a new load request', 'AbortError'),
    );
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: 'Take selfie' }));

    expect(await screen.findByLabelText('Camera preview')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('falls back when the preview cannot play', async () => {
    stubCamera(() =>
      Promise.resolve({ getTracks: () => [{ stop: vi.fn() }] } as unknown as MediaStream),
    );
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockRejectedValue(
      new DOMException('no', 'NotAllowedError'),
    );
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: 'Take selfie' }));

    expect(await screen.findByText('The camera did not start')).toBeTruthy();
  });

  it('waits for the first video frame before it allows a capture', async () => {
    stubCamera(() =>
      Promise.resolve({ getTracks: () => [{ stop: vi.fn() }] } as unknown as MediaStream),
    );
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: 'Take selfie' }));
    const video = await screen.findByLabelText('Camera preview');
    const capture = screen.getByRole('button', { name: 'Capture' });

    expect(capture.hasAttribute('disabled')).toBe(true);
    fireEvent.playing(video);

    expect(capture.hasAttribute('disabled')).toBe(false);
  });

  it('shows a chosen photo and submits it only after confirmation', async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={onSubmit} />);
    const file = photo();

    await user.upload(screen.getByLabelText('Choose a photo'), file);
    expect(screen.getByRole('img', { name: 'Your selfie' })).toBeTruthy();
    expect(onSubmit).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Find my photos' }));

    expect(onSubmit).toHaveBeenCalledWith(file);
  });

  it('frees the preview when the person retakes', async () => {
    const user = userEvent.setup();
    render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.upload(screen.getByLabelText('Choose a photo'), photo());
    await user.click(screen.getByRole('button', { name: 'Retake selfie' }));

    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:selfie');
    expect(screen.queryByRole('img', { name: 'Your selfie' })).toBeNull();
  });

  it.each([
    ['an oversized photo', photo('image/jpeg', SELFIE_MAX_BYTES + 1), 'That photo is over 10 MB'],
    ['an unsupported type', photo('image/heic'), 'That photo could not be read'],
  ])('refuses %s', async (_name, file, message) => {
    // The accept attribute would stop user-event from delivering the wrong type.
    const user = userEvent.setup({ applyAccept: false });
    render(<SelfieCapture onSubmit={vi.fn()} />);

    await user.upload(screen.getByLabelText('Choose a photo'), file);

    expect(screen.getByText(message)).toBeTruthy();
    expect(screen.queryByRole('img', { name: 'Your selfie' })).toBeNull();
  });

  it('shows why the search refused a selfie', () => {
    render(<SelfieCapture onSubmit={vi.fn()} rejection="multiple_faces" />);

    expect(screen.getByRole('alert').textContent).toContain('More than one face');
  });

  it('blocks a second search while one is running', async () => {
    const user = userEvent.setup();
    const view = render(<SelfieCapture onSubmit={vi.fn()} />);
    await user.upload(screen.getByLabelText('Choose a photo'), photo());

    view.rerender(<SelfieCapture onSubmit={vi.fn()} isSearching />);

    expect(screen.getByRole('button', { name: /Searching/ }).hasAttribute('disabled')).toBe(true);
  });
});
