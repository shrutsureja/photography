import type { ReactNode } from 'react';

import { SignedIn } from '@/features/studio-auth/signed-in';

export default function SignedInLayout({ children }: { children: ReactNode }) {
  return <SignedIn>{children}</SignedIn>;
}
