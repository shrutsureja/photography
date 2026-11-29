'use client';

import { RotateCcwIcon } from 'lucide-react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { errorText } from '@/features/studio-api/errors';
import { plural } from '@/features/studio-api/format';
import { type RetryOutcome, useRetryFailed } from '@/features/studio-photos/queries';

function report({ retried, needUpload, errors }: RetryOutcome) {
  const parts = [`${plural(retried, 'photo')} queued again.`];
  if (needUpload > 0) {
    parts.push(`${plural(needUpload, 'file')} must be uploaded again: choose the same files.`);
  }
  if (errors > 0) parts.push(`${plural(errors, 'photo')} could not be retried.`);
  const message = parts.join(' ');
  if (needUpload > 0 || errors > 0) toast.warning(message);
  else toast.success(message);
}

export function RetryFailedButton({
  eventId,
  folderId = null,
}: {
  eventId: string;
  folderId?: string | null;
}) {
  const retry = useRetryFailed(eventId);
  return (
    <Button
      variant="outline"
      size="sm"
      disabled={retry.isPending}
      onClick={() =>
        retry.mutate(folderId, {
          onSuccess: report,
          onError: (error) => toast.error(errorText(error)),
        })
      }
    >
      {retry.isPending ? (
        <Spinner data-icon="inline-start" />
      ) : (
        <RotateCcwIcon aria-hidden="true" data-icon="inline-start" />
      )}
      Retry failed
    </Button>
  );
}
