'use client';

import type { ReactNode } from 'react';

import { UploadProvider } from '@/features/studio-upload/upload-provider';

/**
 * Around every studio page, sign-in included: an upload paused by an ended session is still there
 * after signing in again.
 */
export function StudioRoot({ children }: { children: ReactNode }) {
  return (
    // Denser sizes from tablet width up (styles/tokens.css).
    <div data-surface="studio">
      <UploadProvider>{children}</UploadProvider>
    </div>
  );
}
