'use client';

import { ExternalLinkIcon, KeyRoundIcon, SendIcon } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/studio/confirm-dialog';
import { CopyButton } from '@/components/studio/copy-button';
import { PageBody, PageHeader } from '@/components/studio/page';
import { EventStatusBadge } from '@/components/studio/status-badges';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button, buttonVariants } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { Switch } from '@/components/ui/switch';
import { errorText } from '@/features/studio-api/errors';
import type { EventUpdate } from '@/features/studio-api/types';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { QrCard } from '@/features/studio-events/qr-card';
import { useNewUnlockCode, useUpdateEvent } from '@/features/studio-events/queries';

function GuestAccessCard({ onUnpublish }: { onUnpublish: () => void }) {
  const event = useCurrentEvent();
  const update = useUpdateEvent(event.id);
  const published = event.status === 'published';

  function change(changes: EventUpdate, message: string) {
    update.mutate(changes, {
      onSuccess: () => toast.success(message),
      onError: (error) => toast.error(errorText(error)),
    });
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Guest access</h2>
        </CardTitle>
        <CardDescription>
          {published
            ? 'Published: guests who open the link can enter.'
            : 'Draft: the link shows nothing to guests.'}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-stack">
        <label className="flex min-h-control-sm cursor-pointer items-start gap-3">
          <Switch
            checked={event.browse_public}
            disabled={update.isPending}
            onCheckedChange={(checked) =>
              change(
                { browse_public: checked },
                checked ? 'Guests can browse public folders.' : 'Guests now see only their own photos.',
              )
            }
          />
          <span className="flex flex-col">
            <span className="font-semibold">Browse all public photos</span>
            <span className="text-sm text-muted-foreground">
              Off: guests see only the photos their selfie finds.
            </span>
          </span>
        </label>
        {published ? (
          <Button variant="secondary" size="sm" onClick={onUnpublish}>
            Unpublish
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}

function UnlockCodeCard() {
  const event = useCurrentEvent();
  const newCode = useNewUnlockCode(event.id);
  const [confirming, setConfirming] = useState(false);
  const code = newCode.data?.code;

  function make() {
    newCode.mutate(undefined, {
      onError: (error) => toast.error(errorText(error)),
      onSettled: () => setConfirming(false),
    });
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Private folders</h2>
        </CardTitle>
        <CardDescription>
          The unlock code opens private folders. Give it to the couple only.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-stack">
        {code ? (
          <>
            <Alert variant="warning">
              <KeyRoundIcon aria-hidden="true" />
              <AlertTitle>Copy it now</AlertTitle>
              <AlertDescription>The code is shown only once.</AlertDescription>
            </Alert>
            <p className="font-mono text-3xl font-extrabold tracking-widest break-all">{code}</p>
            <CopyButton value={code} label="Copy code" copiedMessage="Code copied." variant="outline" />
          </>
        ) : (
          <p className="text-muted-foreground">
            {event.has_unlock_code
              ? 'This event has a code. It cannot be shown again; make a new one if it is lost.'
              : 'No code yet, so nobody can open private folders.'}
          </p>
        )}
        <Button
          variant="secondary"
          disabled={newCode.isPending}
          onClick={() => (event.has_unlock_code ? setConfirming(true) : make())}
        >
          {newCode.isPending ? <Spinner data-icon="inline-start" /> : null}
          {event.has_unlock_code ? 'Make a new code' : 'Make unlock code'}
        </Button>
      </CardContent>
      <ConfirmDialog
        open={confirming}
        title="Make a new code?"
        description="The old code stops working, and everyone who used it has to enter the new one."
        confirmLabel="Make new code"
        pending={newCode.isPending}
        onConfirm={make}
        onClose={() => setConfirming(false)}
      />
    </Card>
  );
}

export function ShareScreen() {
  const event = useCurrentEvent();
  const update = useUpdateEvent(event.id);
  const [dialog, setDialog] = useState<'publish' | 'unpublish' | null>(null);
  const published = event.status === 'published';

  function setStatus(status: 'draft' | 'published') {
    update.mutate(
      { status },
      {
        onSuccess: () =>
          toast.success(status === 'published' ? 'Event published.' : 'Event is a draft again.'),
        onError: (error) => toast.error(errorText(error)),
        onSettled: () => setDialog(null),
      },
    );
  }

  return (
    <PageBody
      action={
        published ? (
          <CopyButton size="lg" value={event.share_url} label="Copy guest link" copiedMessage="Link copied." />
        ) : (
          <Button size="lg" onClick={() => setDialog('publish')}>
            <SendIcon aria-hidden="true" data-icon="inline-start" />
            Publish event
          </Button>
        )
      }
    >
      <PageHeader
        title="Share with guests"
        description={event.name}
        aside={<EventStatusBadge status={event.status} />}
      />
      <div className="grid items-start gap-stack lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Guest link</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-stack">
            <p className="font-semibold break-all select-all">{event.share_url}</p>
            <div className="flex flex-wrap gap-2">
              <CopyButton value={event.share_url} label="Copy link" copiedMessage="Link copied." variant="outline" />
              {published ? (
                <a
                  href={event.share_url}
                  target="_blank"
                  rel="noreferrer"
                  className={buttonVariants({ variant: 'secondary' })}
                >
                  <ExternalLinkIcon aria-hidden="true" data-icon="inline-start" />
                  Open as guest
                </a>
              ) : null}
            </div>
          </CardContent>
        </Card>
        <GuestAccessCard onUnpublish={() => setDialog('unpublish')} />
        <QrCard url={event.share_url} eventName={event.name} />
        <UnlockCodeCard />
      </div>
      <ConfirmDialog
        open={dialog === 'publish'}
        title="Publish this event?"
        description="Anyone with the link can enter and see photos in public folders. Private folders stay hidden."
        confirmLabel="Publish"
        pending={update.isPending}
        onConfirm={() => setStatus('published')}
        onClose={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog === 'unpublish'}
        title="Unpublish this event?"
        description="The link stops working for every guest until you publish again. Prepared ZIP downloads expire."
        confirmLabel="Unpublish"
        destructive
        pending={update.isPending}
        onConfirm={() => setStatus('draft')}
        onClose={() => setDialog(null)}
      />
    </PageBody>
  );
}
