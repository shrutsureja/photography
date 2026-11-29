import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import { StudioRoot } from '@/features/studio-auth/studio-root';

export const metadata: Metadata = {
  title: 'Photo studio',
};

export default function StudioLayout({ children }: { children: ReactNode }) {
  return <StudioRoot>{children}</StudioRoot>;
}
