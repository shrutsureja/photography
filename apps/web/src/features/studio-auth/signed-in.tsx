'use client';

import { useRouter } from 'next/navigation';
import { type ReactNode, useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/studio/confirm-dialog';
import { StudioShell } from '@/components/studio/studio-shell';
import { errorText } from '@/features/studio-api/errors';
import { RequireSession } from '@/features/studio-auth/require-session';
import { LOGIN_PATH, useLogout } from '@/features/studio-auth/session';
import { UploadBanner } from '@/features/studio-upload/upload-banner';
import { isUnfinished, useUpload } from '@/features/studio-upload/upload-provider';

function Shell({ email, children }: { email: string; children: ReactNode }) {
  const router = useRouter();
  const logout = useLogout();
  const { snapshot, discard } = useUpload();
  const [confirming, setConfirming] = useState(false);

  function signOut() {
    // Before signing out, so files that already arrived can still be reported.
    discard();
    logout.mutate(undefined, {
      onSuccess: () => router.replace(LOGIN_PATH),
      onError: (error) => toast.error(errorText(error)),
    });
  }

  return (
    <StudioShell
      email={email}
      banner={<UploadBanner />}
      onSignOut={() => (isUnfinished(snapshot) ? setConfirming(true) : signOut())}
    >
      {children}
      <ConfirmDialog
        open={confirming}
        title="Sign out during an upload?"
        description="The upload stops. Choose the same files later to send the rest."
        confirmLabel="Sign out"
        destructive
        pending={logout.isPending}
        onConfirm={signOut}
        onClose={() => setConfirming(false)}
      />
    </StudioShell>
  );
}

/** Everything behind the sign-in. */
export function SignedIn({ children }: { children: ReactNode }) {
  return <RequireSession>{(email) => <Shell email={email}>{children}</Shell>}</RequireSession>;
}
