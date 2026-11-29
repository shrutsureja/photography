'use client';

import { DownloadIcon } from 'lucide-react';
import { useMemo } from 'react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { qrMatrix, qrPng } from '@/features/studio-events/qr';

function fileName(eventName: string): string {
  const safe = eventName.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
  return `${safe || 'event'}-qr.png`;
}

export function QrCard({ url, eventName }: { url: string; eventName: string }) {
  const matrix = useMemo(() => qrMatrix(url), [url]);

  async function download() {
    try {
      const href = URL.createObjectURL(await qrPng(matrix));
      const link = document.createElement('a');
      link.href = href;
      link.download = fileName(eventName);
      link.click();
      // Revoked on the next turn, after the browser has started the download.
      setTimeout(() => URL.revokeObjectURL(href), 0);
    } catch {
      toast.error('Could not save the image. Take a screenshot of the code instead.');
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>QR code</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-center gap-stack">
        <svg
          viewBox={`0 0 ${matrix.size} ${matrix.size}`}
          role="img"
          aria-label="QR code for the guest link"
          shapeRendering="crispEdges"
          // Dark on light in both themes, so any scanner reads it.
          className="size-56 rounded-sm border bg-stage-foreground text-stage"
        >
          <path d={matrix.path} fill="currentColor" />
        </svg>
        <p className="text-muted-foreground">Print it for the venue.</p>
        <Button variant="outline" onClick={() => void download()}>
          <DownloadIcon aria-hidden="true" data-icon="inline-start" />
          Download PNG
        </Button>
      </CardContent>
    </Card>
  );
}
