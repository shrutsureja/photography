'use client';

import {
  CircleCheckIcon,
  InfoIcon,
  Loader2Icon,
  OctagonXIcon,
  TriangleAlertIcon,
} from 'lucide-react';
import type { CSSProperties } from 'react';
import { Toaster as Sonner, type ToasterProps } from 'sonner';

// Colours come from the tokens, so toasts follow light and dark without a theme provider.
// CSSProperties has no index signature for custom properties, hence the intersection.
const TOAST_STYLE: CSSProperties & Record<`--${string}`, string> = {
  '--normal-bg': 'var(--popover)',
  '--normal-text': 'var(--popover-foreground)',
  '--normal-border': 'var(--border)',
  '--border-radius': 'min(var(--corner-control), 1rem)',
  fontFamily: 'var(--font-family-sans)',
};

function Toaster(props: ToasterProps) {
  return (
    <Sonner
      theme="system"
      className="toaster group"
      icons={{
        success: <CircleCheckIcon className="size-5 text-success" />,
        info: <InfoIcon className="size-5 text-primary" />,
        warning: <TriangleAlertIcon className="size-5 text-warning" />,
        error: <OctagonXIcon className="size-5 text-destructive" />,
        loading: <Loader2Icon className="size-5 animate-spin" />,
      }}
      style={TOAST_STYLE}
      toastOptions={{ classNames: { toast: 'text-body!', description: 'text-muted-foreground!' } }}
      {...props}
    />
  );
}

export { Toaster };
