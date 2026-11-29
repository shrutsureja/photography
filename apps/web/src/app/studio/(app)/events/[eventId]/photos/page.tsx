import { Suspense } from 'react';

import { PhotosScreen } from '@/features/studio-photos/photos-screen';

export default function Page() {
  // The screen reads the query string, which only exists in the browser.
  return (
    <Suspense>
      <PhotosScreen />
    </Suspense>
  );
}
