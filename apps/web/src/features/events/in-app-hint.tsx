'use client';

import { CopyIcon, TriangleAlertIcon } from 'lucide-react';
import { toast } from 'sonner';

import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { useInAppBrowser } from '@/lib/use-in-app-browser';

async function copyLink(): Promise<void> {
  // The event's own link, without the screen or photo the guest happens to be on.
  const link = `${window.location.origin}${window.location.pathname.split('/').slice(0, 3).join('/')}`;
  try {
    await navigator.clipboard.writeText(link);
    toast.success('Link copied. Paste it into your browser.');
  } catch {
    toast.error('Could not copy. Use the menu and choose "Open in browser".');
  }
}

/** Shown inside WhatsApp and other in-app browsers, where the camera and downloads can fail. */
export function InAppHint({ className }: { className?: string }) {
  const inApp = useInAppBrowser();
  if (!inApp) return null;
  return (
    <Alert variant="warning" className={className}>
      <TriangleAlertIcon aria-hidden="true" />
      <AlertDescription>
        Camera or download not working? Open the menu and choose &quot;Open in browser&quot;.
        <Button variant="link" size="sm" className="flex px-0" onClick={() => void copyLink()}>
          <CopyIcon aria-hidden="true" data-icon="inline-start" />
          Copy link
        </Button>
      </AlertDescription>
    </Alert>
  );
}
