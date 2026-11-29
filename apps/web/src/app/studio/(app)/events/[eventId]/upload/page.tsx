import { Suspense } from 'react';

import { UploadScreen } from '@/features/studio-upload/upload-screen';

export default function Page() {
  // The screen reads the query string, which only exists in the browser.
  return (
    <Suspense>
      <UploadScreen />
    </Suspense>
  );
}
