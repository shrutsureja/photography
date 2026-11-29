/** The `error` of a failed photo, as the API names it (docs/features/upload-processing.md). */
const REASONS: Record<string, string> = {
  size_mismatch: 'The upload did not arrive complete. Upload this file again.',
  original_missing: 'The file is missing from storage. Upload it again.',
  checksum_mismatch: 'The stored file is damaged. Upload it again.',
  unreadable: 'The file cannot be opened. Export it again.',
  too_large: 'The image has too many pixels. Export it smaller.',
  storage_error: 'Storage had a problem. Retry.',
  face_engine_error: 'Face detection failed. Retry.',
  processing_error: 'Processing failed. Retry.',
  processing_interrupted: 'Processing was interrupted. Retry.',
};

/** Retrying cannot fix these: the bucket does not hold the registered file. */
const NEEDS_UPLOAD: ReadonlySet<string> = new Set([
  'size_mismatch',
  'original_missing',
  'checksum_mismatch',
]);

export function failureText(error: string | null): string {
  return (error && REASONS[error]) || 'Processing failed. Retry.';
}

export function needsUpload(error: string | null): boolean {
  return error !== null && NEEDS_UPLOAD.has(error);
}
