import type { Metadata } from 'next';

import { DesignPage } from '@/app/design/_components/design-page';

export const metadata: Metadata = { title: 'Design system' };

export default function Page() {
  return <DesignPage />;
}
