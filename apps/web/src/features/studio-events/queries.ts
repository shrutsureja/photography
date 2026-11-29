import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { studioKeys } from '@/features/studio-api/keys';
import { fetchAllPages } from '@/features/studio-api/pages';
import type {
  EventCreate,
  EventUpdate,
  Folder,
  FolderUpdate,
  StudioEvent,
  UnlockCode,
} from '@/features/studio-api/types';
import { apiRequest } from '@/lib/api/client';

export function useEvents() {
  return useQuery({
    queryKey: studioKeys.events,
    queryFn: ({ signal }) => fetchAllPages<StudioEvent>('/events', signal),
  });
}

export function useEvent(eventId: string) {
  return useQuery({
    queryKey: studioKeys.event(eventId),
    queryFn: ({ signal }) => apiRequest<StudioEvent>(`/events/${eventId}`, { signal }),
  });
}

export function useFolders(eventId: string) {
  return useQuery({
    queryKey: studioKeys.folders(eventId),
    queryFn: ({ signal }) => fetchAllPages<Folder>(`/events/${eventId}/folders`, signal),
  });
}

/** Photo counts and states changed: everything about this event is read again. */
export function refreshEvent(queryClient: QueryClient, eventId: string): void {
  void queryClient.invalidateQueries({ queryKey: studioKeys.event(eventId) });
  void queryClient.invalidateQueries({ queryKey: studioKeys.events });
}

export function useCreateEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (event: EventCreate) =>
      apiRequest<StudioEvent>('/events', { method: 'POST', json: event }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: studioKeys.events }),
  });
}

export function useUpdateEvent(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (changes: EventUpdate) =>
      apiRequest<StudioEvent>(`/events/${eventId}`, { method: 'PATCH', json: changes }),
    onSuccess: (event) => {
      queryClient.setQueryData(studioKeys.event(eventId), event);
      void queryClient.invalidateQueries({ queryKey: studioKeys.events });
    },
  });
}

export function useCreateFolder(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    // No visibility is sent: the API makes every new folder private.
    mutationFn: (name: string) =>
      apiRequest<Folder>(`/events/${eventId}/folders`, { method: 'POST', json: { name } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: studioKeys.folders(eventId) }),
  });
}

export function useUpdateFolder(eventId: string, folderId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (changes: FolderUpdate) =>
      apiRequest<Folder>(`/folders/${folderId}`, { method: 'PATCH', json: changes }),
    // Awaited, so a switch never shows the old state after the change was accepted.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: studioKeys.folders(eventId) }),
  });
}

export function useDeleteFolder(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (folderId: string) =>
      apiRequest<void>(`/folders/${folderId}`, { method: 'DELETE' }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: studioKeys.folders(eventId) }),
  });
}

export function useNewUnlockCode(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiRequest<UnlockCode>(`/events/${eventId}/unlock-code`, { method: 'POST' }),
    // The code is shown once, so it is not kept after the screen is left.
    gcTime: 0,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: studioKeys.event(eventId), exact: true }),
  });
}
