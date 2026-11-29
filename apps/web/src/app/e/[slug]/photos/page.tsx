import { Suspense } from 'react';

import { GallerySkeleton } from '@/features/events/skeletons';
import { PhotosScreen } from '@/features/gallery/photos-screen';

export default function Page() {
  return (
    <Suspense fallback={<GallerySkeleton />}>
      <PhotosScreen />
    </Suspense>
  );
}
