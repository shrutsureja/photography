import type { ContentType } from '@/features/studio-api/types';

/** The API's limits (docs/features/upload-processing.md). */
export const MAX_FILE_BYTES = 60 * 1024 * 1024;
const MAX_NAME_LENGTH = 255;

const TYPE_BY_EXTENSION: Record<string, ContentType> = {
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  png: 'image/png',
  webp: 'image/webp',
};
const ACCEPTED_TYPES: ReadonlySet<string> = new Set(Object.values(TYPE_BY_EXTENSION));
export const ACCEPT_ATTRIBUTE = [...ACCEPTED_TYPES].join(',');

export interface SelectedFile {
  file: File;
  name: string;
  /** Where the file sits in the chosen folder: tells same-named files apart. */
  path: string;
  contentType: ContentType;
}

export interface SkippedFiles {
  /** Not JPEG, PNG or WebP. */
  type: number;
  empty: number;
  tooLarge: number;
}

export interface Selection {
  accepted: SelectedFile[];
  skipped: SkippedFiles;
}

function contentTypeOf(file: File): ContentType | undefined {
  const extension = file.name.slice(file.name.lastIndexOf('.') + 1).toLowerCase();
  // Some systems report no type, so the extension is the fallback.
  if (file.type && !ACCEPTED_TYPES.has(file.type)) return undefined;
  const reported = Object.values(TYPE_BY_EXTENSION).find((type) => type === file.type);
  return reported ?? TYPE_BY_EXTENSION[extension];
}

/** The API refuses control characters and very long names. */
function cleanName(name: string): string {
  return name.replace(/\p{Cc}/gu, '').slice(-MAX_NAME_LENGTH) || 'photo';
}

function isHidden(path: string): boolean {
  return path.split('/').some((part) => part.startsWith('.'));
}

/** What of a chosen set can be uploaded, in a stable order. Hidden files are ignored silently. */
export function readSelection(files: Iterable<File>): Selection {
  const selection: Selection = { accepted: [], skipped: { type: 0, empty: 0, tooLarge: 0 } };
  for (const file of files) {
    const path = file.webkitRelativePath || file.name;
    if (isHidden(path)) continue;
    const contentType = contentTypeOf(file);
    if (!contentType) selection.skipped.type += 1;
    else if (file.size === 0) selection.skipped.empty += 1;
    else if (file.size > MAX_FILE_BYTES) selection.skipped.tooLarge += 1;
    else selection.accepted.push({ file, name: cleanName(file.name), path, contentType });
  }
  selection.accepted.sort((a, b) => a.path.localeCompare(b.path, undefined, { numeric: true }));
  return selection;
}
