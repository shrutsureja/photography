'use client';

import { CopyIcon } from 'lucide-react';
import type { ComponentProps } from 'react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';

export function CopyButton({
  value,
  label,
  copiedMessage,
  ...props
}: ComponentProps<typeof Button> & { value: string; label: string; copiedMessage: string }) {
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      toast.success(copiedMessage);
    } catch {
      // Blocked by the browser, or the page is not on HTTPS. The text stays on screen to select.
      toast.error('Could not copy. Select the text and copy it by hand.');
    }
  }

  return (
    <Button onClick={() => void copy()} {...props}>
      <CopyIcon aria-hidden="true" data-icon="inline-start" />
      {label}
    </Button>
  );
}
