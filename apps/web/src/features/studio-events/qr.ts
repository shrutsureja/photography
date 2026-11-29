import { encode } from 'uqr';

/** The white margin scanners need around the code, in modules. */
const QUIET_ZONE = 4;
const MIN_FILE_PIXELS = 1200;

export interface QrMatrix {
  size: number;
  /** One SVG path covering every dark module, in a `0 0 size size` view box. */
  path: string;
  modules: boolean[][];
}

export function qrMatrix(text: string): QrMatrix {
  const { size, data } = encode(text, { ecc: 'M', border: QUIET_ZONE });
  const path = data
    .flatMap((row, y) => row.map((dark, x) => (dark ? `M${x} ${y}h1v1h-1z` : '')))
    .join('');
  return { size, path, modules: data };
}

/** A PNG big enough to print for the venue. */
export function qrPng(matrix: QrMatrix): Promise<Blob> {
  const scale = Math.ceil(MIN_FILE_PIXELS / matrix.size);
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = matrix.size * scale;
  const context = canvas.getContext('2d');
  if (!context) return Promise.reject(new Error('Canvas is not available'));
  // A printed QR is pure black on white whatever the theme: this is a file, not the screen.
  context.fillStyle = 'white';
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = 'black';
  matrix.modules.forEach((row, y) =>
    row.forEach((dark, x) => {
      if (dark) context.fillRect(x * scale, y * scale, scale, scale);
    }),
  );
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('Could not draw the image'))),
      'image/png',
    ),
  );
}
