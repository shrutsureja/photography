import type { ReactNode } from 'react';

import { EventGate } from '@/features/studio-events/current-event';

export default function EventLayout({ children }: { children: ReactNode }) {
  return <EventGate>{children}</EventGate>;
}
