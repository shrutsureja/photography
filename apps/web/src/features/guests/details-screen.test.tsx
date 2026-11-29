import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { DetailsScreen } from '@/features/guests/details-screen';
import { apiError, EVENT, fakeApi, json, renderGuest, SESSION, SLUG } from '@/test/guest';

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock('next/navigation', () => ({
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams(),
}));

function api(consented: boolean) {
  return fakeApi((call) =>
    call.path === '/session' ? apiError(401, 'unauthorized') : json({ ...SESSION, consented }),
  );
}

async function fillIn() {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText('Name'), 'Asha');
  await user.type(screen.getByLabelText('Phone number'), '90000 00001');
  return user;
}

beforeEach(() => router.push.mockClear());

describe('details screen', () => {
  it('leaves consent unticked and sends none unless the guest ticks it', async () => {
    const calls = api(false);
    renderGuest(<DetailsScreen />);
    const user = await fillIn();

    expect(screen.getByRole('checkbox').getAttribute('aria-checked')).toBe('false');
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    await waitFor(() => expect(router.push).toHaveBeenCalledWith(`/e/${SLUG}/photos?tab=all`));
    expect(calls.at(-1)?.body).toMatchObject({ consent_version: null });
  });

  it('sends the event’s consent version when ticked, and goes to the selfie', async () => {
    const calls = api(true);
    renderGuest(<DetailsScreen />);
    const user = await fillIn();

    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    await waitFor(() => expect(router.push).toHaveBeenCalledWith(`/e/${SLUG}/selfie`));
    expect(calls.at(-1)?.body).toMatchObject({ consent_version: EVENT.consent_version });
  });

  it('does not send a form with a bad phone number', async () => {
    const calls = api(false);
    renderGuest(<DetailsScreen />);
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText('Name'), 'Asha');
    await user.type(screen.getByLabelText('Phone number'), '123');

    await user.click(screen.getByRole('button', { name: 'Continue' }));

    expect(screen.getByText('Enter a phone number with 7 to 15 digits.')).toBeTruthy();
    expect(calls.map((call) => call.path)).toEqual(['/session']);
  });
});
