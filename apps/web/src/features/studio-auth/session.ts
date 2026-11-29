import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { studioKeys } from '@/features/studio-api/keys';
import type { User } from '@/features/studio-api/types';
import { apiRequest } from '@/lib/api/client';

export const LOGIN_PATH = '/studio/login';
export const STUDIO_HOME = '/studio';

export function useSession() {
  return useQuery({
    queryKey: studioKeys.me,
    queryFn: ({ signal }) => apiRequest<User>('/auth/me', { signal }),
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (credentials: { email: string; password: string }) =>
      apiRequest<User>('/auth/login', { method: 'POST', json: credentials }),
    onSuccess: (user) => {
      // Nothing cached for an earlier account may show up for this one.
      queryClient.clear();
      queryClient.setQueryData(studioKeys.me, user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => queryClient.clear(),
  });
}

/** Only a path inside the studio is followed after signing in: never another site. */
export function safeNextPath(next: string | null): string {
  if (!next) return STUDIO_HOME;
  const inStudio = next === STUDIO_HOME || next.startsWith(`${STUDIO_HOME}/`);
  return inStudio && !next.startsWith(LOGIN_PATH) ? next : STUDIO_HOME;
}
