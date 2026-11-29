'use client';

import { PauseCircleIcon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { formatCount } from '@/features/studio-api/format';
import { isUnfinished, useUpload } from '@/features/studio-upload/upload-provider';

/** Shown on every other studio page while an upload is going, with the way back to it. */
export function UploadBanner() {
  const { snapshot } = useUpload();
  const pathname = usePathname();
  if (!snapshot || !isUnfinished(snapshot)) return null;
  const path = `/studio/events/${snapshot.eventId}/upload`;
  if (pathname === path) return null;
  const sent = snapshot.counts.done + snapshot.counts.duplicate + snapshot.counts.confirming;
  const paused = snapshot.phase === 'paused';
  const Icon = paused ? PauseCircleIcon : UploadIcon;

  return (
    <Link
      href={`${path}?folder=${snapshot.folderId}`}
      className="flex min-h-control-sm items-center gap-2 border-b bg-accent px-gutter py-2 font-semibold text-accent-foreground"
    >
      <Icon aria-hidden="true" className="size-5 shrink-0" />
      {paused ? 'Upload paused' : 'Uploading'}: {formatCount(sent)} of{' '}
      {formatCount(snapshot.total)}
    </Link>
  );
}
