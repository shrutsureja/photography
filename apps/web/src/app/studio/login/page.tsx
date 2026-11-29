import { Suspense } from 'react';

import { LoginScreen } from '@/features/studio-auth/login-screen';

export default function LoginPage() {
  // The screen reads the query string, which only exists in the browser.
  return (
    <Suspense>
      <LoginScreen />
    </Suspense>
  );
}
