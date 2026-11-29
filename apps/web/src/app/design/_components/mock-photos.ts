import type { GalleryPhoto } from '@/components/photo/types';

/*
 * Stand-ins for photographs: generated gradients, never pictures of people. These colours are fake
 * image data, not interface colours, so they do not come from the design tokens.
 */
const SWATCHES = [
  ['#e9b44c', '#8c2f39'],
  ['#c5d5c0', '#4d6f5a'],
  ['#f1c9a5', '#a4503c'],
  ['#8fa9c4', '#2e425c'],
  ['#d9567a', '#5e1b3a'],
  ['#f6e2b3', '#b07d2b'],
  ['#7d6b91', '#2d2740'],
  ['#e58f4e', '#6d2e18'],
] as const;

const SIZES = [
  { width: 1600, height: 1067 },
  { width: 1067, height: 1600 },
  { width: 1600, height: 1200 },
  { width: 1600, height: 1600 },
  { width: 1200, height: 1600 },
] as const;

function gradient(width: number, height: number, [from, to]: readonly [string, string], label: number): string {
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}">` +
    `<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${from}"/>` +
    `<stop offset="1" stop-color="${to}"/></linearGradient></defs>` +
    `<rect width="100%" height="100%" fill="url(#g)"/>` +
    `<text x="50%" y="50%" fill="white" font-family="sans-serif" font-size="160" text-anchor="middle">${label}</text></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

export function makeMockPhotos(count: number): GalleryPhoto[] {
  return Array.from({ length: count }, (_, index) => {
    // The modulo keeps both lookups in range, which the type system cannot see.
    const { width, height } = SIZES[index % SIZES.length] ?? SIZES[0];
    const url = gradient(width, height, SWATCHES[index % SWATCHES.length] ?? SWATCHES[0], index + 1);
    return { id: `mock-${index + 1}`, width, height, thumb_url: url, preview_url: url };
  });
}
