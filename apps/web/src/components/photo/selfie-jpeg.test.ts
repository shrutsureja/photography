import { describe, expect, it } from 'vitest';

import { selfieSize } from '@/components/photo/selfie-jpeg';

describe('selfieSize', () => {
  it.each([
    [{ width: 4000, height: 3000 }, { width: 1280, height: 960 }],
    [{ width: 3000, height: 4000 }, { width: 960, height: 1280 }],
    [{ width: 640, height: 480 }, { width: 640, height: 480 }],
  ])('fits %j into 1280 px without scaling up', (size, expected) => {
    expect(selfieSize(size)).toEqual(expected);
  });
});
