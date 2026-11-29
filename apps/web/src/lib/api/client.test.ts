// @vitest-environment node
import { describe, expect, it, vi } from 'vitest';

import { ApiError, apiRequest, NETWORK_ERROR_CODE } from '@/lib/api/client';

function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn<typeof fetch>(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('apiRequest', () => {
  it('prefixes the API base and sends no CSRF header on reads', async () => {
    const fetchMock = stubFetch(Response.json({ id: '1' }));

    await expect(apiRequest('/auth/me')).resolves.toEqual({ id: '1' });

    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe('/api/v1/auth/me');
    expect(new Headers(init?.headers).has('X-Requested-With')).toBe(false);
  });

  it('marks state changes and encodes JSON', async () => {
    const fetchMock = stubFetch(new Response(null, { status: 204 }));

    await expect(
      apiRequest('/auth/login', { method: 'POST', json: { email: 'a@example.com' } }),
    ).resolves.toBeUndefined();

    const [, init] = fetchMock.mock.calls[0]!;
    expect(new Headers(init?.headers).get('X-Requested-With')).toBe('photo');
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json');
    expect(init?.body).toBe('{"email":"a@example.com"}');
  });

  it('leaves the content type of a multipart body to the browser', async () => {
    const fetchMock = stubFetch(Response.json({}));

    await apiRequest('/public/events/x/searches', { method: 'POST', form: new FormData() });

    const [, init] = fetchMock.mock.calls[0]!;
    expect(new Headers(init?.headers).has('Content-Type')).toBe(false);
  });

  it('turns the error envelope into an ApiError', async () => {
    stubFetch(
      Response.json(
        { error: { code: 'no_face', message: 'No face found', details: {} } },
        { status: 422 },
      ),
    );

    await expect(apiRequest('/x', { method: 'POST' })).rejects.toMatchObject({
      status: 422,
      code: 'no_face',
      message: 'No face found',
    });
  });

  it('copes with an error that is not our envelope', async () => {
    stubFetch(new Response('<html>Bad gateway</html>', { status: 502 }));

    await expect(apiRequest('/x')).rejects.toMatchObject({ status: 502, code: 'unknown_error' });
  });

  it('reports a network failure as an ApiError', async () => {
    stubFetch(new TypeError('offline'));

    const failure = apiRequest('/x');

    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({ status: 0, code: NETWORK_ERROR_CODE });
  });
});
