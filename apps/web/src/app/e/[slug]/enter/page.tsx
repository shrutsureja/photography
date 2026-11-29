import { Suspense } from 'react';

import { LandingSkeleton } from '@/features/events/skeletons';
import { DetailsScreen } from '@/features/guests/details-screen';

export default function Page() {
  return (
    <Suspense fallback={<LandingSkeleton />}>
      <DetailsScreen />
    </Suspense>
  );
}
