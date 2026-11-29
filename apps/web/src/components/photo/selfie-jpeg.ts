/** Enough for face matching, and small enough to send quickly on mobile data. */
export const SELFIE_MAX_EDGE = 1280;
const JPEG_QUALITY = 0.9;

export interface Size {
  width: number;
  height: number;
}

/** The size scaled down so its longer side fits `SELFIE_MAX_EDGE`. Never scaled up. */
export function selfieSize({ width, height }: Size): Size {
  const scale = Math.min(1, SELFIE_MAX_EDGE / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

function drawToJpeg(source: CanvasImageSource, size: Size): Promise<Blob | null> {
  const canvas = document.createElement('canvas');
  const target = selfieSize(size);
  canvas.width = target.width;
  canvas.height = target.height;
  const context = canvas.getContext('2d');
  if (!context) return Promise.resolve(null);

  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', JPEG_QUALITY));
}

/** The current video frame as the camera saw it (not mirrored), or null if there is no frame yet. */
export function frameToJpeg(video: HTMLVideoElement): Promise<Blob | null> {
  const { videoWidth: width, videoHeight: height } = video;
  if (!width || !height) return Promise.resolve(null);
  return drawToJpeg(video, { width, height });
}

/** A chosen picture as a small upright JPEG, or null when this browser cannot read it. */
export async function fileToJpeg(file: Blob): Promise<Blob | null> {
  if (typeof createImageBitmap !== 'function') return null;
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
  } catch {
    // Not a picture this browser can decode. The caller decides what to do with the file.
    return null;
  }
  try {
    return await drawToJpeg(bitmap, bitmap);
  } finally {
    bitmap.close();
  }
}
