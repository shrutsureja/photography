'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { type FormEvent, type ReactElement, useState } from 'react';

import { Button, buttonVariants } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Field, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Spinner } from '@/components/ui/spinner';
import { guestKeys } from '@/features/events/api';
import { forgetPhotos, unlockEvent, withSession } from '@/features/guests/api';
import { guestRoutes } from '@/features/guests/routes';
import { ApiError, isApiError } from '@/lib/api/client';

function unlockProblem(error: unknown): string {
  if (isApiError(error, 422, 'invalid_code')) {
    return 'That code is not right. Check it with the couple.';
  }
  if (isApiError(error, 429)) return 'Too many tries. Wait 15 minutes, then try again.';
  return error instanceof ApiError ? error.message : 'Try again.';
}

/** The code that opens the private folders. A search made before unlocking does not gain them. */
export function UnlockDialog({ slug, trigger }: { slug: string; trigger: ReactElement }) {
  const client = useQueryClient();
  const routes = guestRoutes(slug);
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState('');
  const [unlocked, setUnlocked] = useState(false);

  const unlock = useMutation({
    mutationFn: () => withSession(client, slug, unlockEvent(slug, code.trim())),
    onSuccess: () => setUnlocked(true),
  });

  /** Applied on the way out: applying it at once would change the screen under the dialog. */
  function apply(): void {
    setOpen(false);
    if (!unlocked) return;
    forgetPhotos(client, slug);
    void client.invalidateQueries({ queryKey: guestKeys.session(slug) });
  }

  function handleSubmit(event: FormEvent): void {
    event.preventDefault();
    if (code.trim()) unlock.mutate();
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (next) setOpen(true);
        else apply();
      }}
    >
      <DialogTrigger render={trigger} />
      <DialogContent>
        {unlocked ? (
          <>
            <DialogHeader>
              <DialogTitle>Private photos unlocked</DialogTitle>
              <DialogDescription>
                Search again to include them in your own photos.
              </DialogDescription>
            </DialogHeader>
            <div className="flex flex-col gap-2">
              <Link href={routes.selfie} onClick={apply} className={buttonVariants({ size: 'lg' })}>
                Search again
              </Link>
              <Link
                href={routes.photos('all')}
                onClick={apply}
                className={buttonVariants({ variant: 'outline' })}
              >
                See all photos
              </Link>
            </div>
          </>
        ) : (
          <form onSubmit={handleSubmit} className="flex flex-col gap-stack">
            <DialogHeader>
              <DialogTitle>Unlock private photos</DialogTitle>
              <DialogDescription>The couple can give you an 8 character code.</DialogDescription>
            </DialogHeader>
            <Field data-invalid={unlock.isError}>
              <FieldLabel htmlFor="unlock-code">Code</FieldLabel>
              <Input
                id="unlock-code"
                autoComplete="off"
                autoCapitalize="characters"
                autoCorrect="off"
                spellCheck={false}
                maxLength={40}
                className="uppercase tracking-widest"
                value={code}
                aria-invalid={unlock.isError}
                onChange={(change) => {
                  setCode(change.target.value);
                  if (unlock.isError) unlock.reset();
                }}
              />
              {unlock.isError ? <FieldError>{unlockProblem(unlock.error)}</FieldError> : null}
            </Field>
            <Button type="submit" size="lg" disabled={unlock.isPending || !code.trim()}>
              {unlock.isPending ? <Spinner data-icon="inline-start" /> : null}
              Unlock
            </Button>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
