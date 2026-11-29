'use client';

import { TriangleAlertIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { MessageScreen } from '@/components/ui/message-screen';

/** A screen that broke while drawing. The error is already in the browser console. */
export default function GuestError({ reset }: { error: Error; reset: () => void }) {
  return (
    <MessageScreen
      icon={<TriangleAlertIcon aria-hidden="true" />}
      title="Something went wrong"
      description="Try again. Your photos are safe."
      actions={
        <Button size="lg" onClick={reset}>
          Try again
        </Button>
      }
    />
  );
}
