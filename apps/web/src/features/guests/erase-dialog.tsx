'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Spinner } from '@/components/ui/spinner';
import { eraseMyData } from '@/features/guests/api';
import { guestRoutes } from '@/features/guests/routes';

export function EraseDialog({ slug }: { slug: string }) {
  const client = useQueryClient();
  const router = useRouter();
  const erase = useMutation({
    mutationFn: () => eraseMyData(client, slug),
    onSuccess: () => {
      toast.success('Your searches are erased.');
      router.replace(guestRoutes(slug).landing);
    },
  });

  return (
    <Dialog>
      <DialogTrigger render={<Button variant="link" />}>Erase my data</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Erase your data?</DialogTitle>
          <DialogDescription>
            This deletes your searches and the list of photos they found, withdraws your agreement to
            face matching and ends your ZIP downloads. It cannot be undone.
          </DialogDescription>
        </DialogHeader>
        {erase.isError ? (
          <p role="alert" className="text-destructive">
            That did not go through. Try again.
          </p>
        ) : null}
        <Button
          variant="destructive"
          size="lg"
          disabled={erase.isPending}
          onClick={() => erase.mutate()}
        >
          {erase.isPending ? <Spinner data-icon="inline-start" /> : null}
          Erase my data
        </Button>
      </DialogContent>
    </Dialog>
  );
}
