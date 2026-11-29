import './globals.css';

import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';

import { Providers } from '@/app/providers';
import { Toaster } from '@/components/ui/sonner';

export const metadata: Metadata = {
  title: 'Event photos',
  description: 'Find your photos with a selfie.',
  // Event galleries are private links: keep them out of search engines.
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  viewportFit: 'cover',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-dvh">
        <Providers>
          {/* Keeps dialog stacking separate from page content (Base UI). */}
          <div className="isolate">{children}</div>
          {/* Outside it, so that a toast shows above the full-screen photo viewer. */}
          <Toaster position="top-center" />
        </Providers>
      </body>
    </html>
  );
}
