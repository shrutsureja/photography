'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';

import { isSelfieRejection, type SelfieRejection } from '@/components/photo/selfie-capture';
import { guestKeys } from '@/features/events/api';
import { updateSession, withSession } from '@/features/guests/api';
import { type SearchResult, sendSelfie } from '@/features/search/send-selfie';
import { ApiError, isApiError } from '@/lib/api/client';

export interface SelfieSearchState {
  isSearching: boolean;
  retryInSeconds: number | null;
  rejection: SelfieRejection | null;
  problem: { title: string; advice: string } | null;
}

const IDLE: SelfieSearchState = {
  isSearching: false,
  retryInSeconds: null,
  rejection: null,
  problem: null,
};

function failure(error: unknown): SelfieSearchState {
  if (isApiError(error, 422) && isSelfieRejection(error.code)) {
    return { ...IDLE, rejection: error.code };
  }
  if (isApiError(error, 413)) return { ...IDLE, rejection: 'unreadable' };
  if (isApiError(error, 503, 'busy')) {
    return {
      ...IDLE,
      problem: { title: 'Still very busy', advice: 'Wait a minute, then search again.' },
    };
  }
  return {
    ...IDLE,
    problem: {
      title: 'The search did not finish',
      advice: error instanceof ApiError ? error.message : 'Try again.',
    },
  };
}

export function useSelfieSearch(slug: string, onFound: (result: SearchResult) => void) {
  const client = useQueryClient();
  const [state, setState] = useState<SelfieSearchState>(IDLE);
  const running = useRef<AbortController | null>(null);

  // Leaving the screen stops the search and any retry still waiting.
  useEffect(() => () => running.current?.abort(), []);

  const cancel = useCallback(() => {
    running.current?.abort();
    running.current = null;
    setState(IDLE);
  }, []);

  async function search(selfie: Blob): Promise<void> {
    running.current?.abort();
    const controller = new AbortController();
    running.current = controller;
    setState({ ...IDLE, isSearching: true });
    try {
      const result = await withSession(
        client,
        slug,
        sendSelfie(slug, selfie, controller.signal, (retryInSeconds) => {
          if (!controller.signal.aborted) setState({ ...IDLE, isSearching: true, retryInSeconds });
        }),
      );
      if (controller.signal.aborted) return;
      client.setQueryData(guestKeys.matchCount(slug, result.search_id), result.match_count);
      updateSession(client, slug, { last_search_id: result.search_id });
      onFound(result);
    } catch (error) {
      if (controller.signal.aborted) return;
      if (isApiError(error, 422, 'consent_required')) {
        updateSession(client, slug, { consented: false });
      }
      if (isApiError(error, 404)) {
        void client.invalidateQueries({ queryKey: guestKeys.event(slug) });
      }
      setState(failure(error));
    }
  }

  return { ...state, search, cancel };
}
