'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';

import { Button, buttonVariants } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Spinner } from '@/components/ui/spinner';
import { sendFeedback } from '@/features/gallery/api';
import { guestRoutes } from '@/features/guests/routes';

/** "Photos of me are missing": the only sign of recall a guest can give us. */
export function MissingPhotosDialog({ slug, searchId }: { slug: string; searchId: string }) {
  const client = useQueryClient();
  const report = useMutation({
    mutationFn: () => sendFeedback(client, slug, searchId, { verdict: 'missing_photos' }),
  });

  return (
    <Dialog>
      <DialogTrigger render={<Button variant="link" />}>Photos of you missing?</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{report.isSuccess ? 'Thank you' : 'Photos of you missing?'}</DialogTitle>
          <DialogDescription>
            {report.isSuccess
              ? 'We noted it. A clearer selfie, facing the light, often finds more.'
              : 'Tell us, so we can make the search better. Photos still being processed can appear in a new search.'}
          </DialogDescription>
        </DialogHeader>
        {report.isError ? (
          <p role="alert" className="text-destructive">
            That did not go through. Try again.
          </p>
        ) : null}
        {report.isSuccess ? (
          <Link href={guestRoutes(slug).selfie} className={buttonVariants({ size: 'lg' })}>
            Take another selfie
          </Link>
        ) : (
          <Button size="lg" disabled={report.isPending} onClick={() => report.mutate()}>
            {report.isPending ? <Spinner data-icon="inline-start" /> : null}
            Report missing photos
          </Button>
        )}
      </DialogContent>
    </Dialog>
  );
}
