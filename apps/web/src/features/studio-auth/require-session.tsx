'use client';

import { useQueryClient } from '@tanstack/react-query';
import { usePathname, useRouter } from 'next/navigation';
import { type ReactNode, useEffect } from 'react';

import { ErrorState, LoadingState } from '@/components/studio/states';
import { isApiError } from '@/features/studio-api/errors';
import { studioKeys } from '@/features/studio-api/keys';
import { LOGIN_PATH, useSession } from '@/features/studio-auth/session';

/** A session can end while a page is open: any 401 makes us ask who we are again. */
function useRecheckOnUnauthorized() {
  const queryClient = useQueryClient();
  useEffect(() => {
    const recheck = (error: unknown) => {
      if (isApiError(error, 401)) {
        void queryClient.invalidateQueries({ queryKey: studioKeys.me });
      }
    };
    const stopQueries = queryClient.getQueryCache().subscribe((event) => {
      if (event.type !== 'updated' || event.action.type !== 'error') return;
      if (event.query.queryKey[1] === studioKeys.me[1]) return;
      recheck(event.action.error);
    });
    const stopMutations = queryClient.getMutationCache().subscribe((event) => {
      if (event.type === 'updated' && event.action.type === 'error') recheck(event.action.error);
    });
    return () => {
      stopQueries();
      stopMutations();
    };
  }, [queryClient]);
}

export function RequireSession({ children }: { children: (email: string) => ReactNode }) {
  const session = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const signedOut = isApiError(session.error, 401);
  useRecheckOnUnauthorized();

  useEffect(() => {
    if (signedOut) router.replace(`${LOGIN_PATH}?next=${encodeURIComponent(pathname)}`);
  }, [signedOut, router, pathname]);

  if (signedOut) return <LoadingState label="Opening sign in" />;
  // A failed background check keeps the page: an upload must not vanish on a network blip.
  if (session.data) return children(session.data.email);
  if (session.isError) {
    return <ErrorState error={session.error} onRetry={() => void session.refetch()} />;
  }
  return <LoadingState label="Loading the studio" />;
}
