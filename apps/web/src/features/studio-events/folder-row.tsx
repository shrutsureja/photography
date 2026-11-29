'use client';

import { ImagesIcon, PencilIcon, Trash2Icon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/studio/confirm-dialog';
import { PrivateBadge, PublicBadge } from '@/components/studio/status-badges';
import { Button, buttonVariants } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { errorText } from '@/features/studio-api/errors';
import { plural } from '@/features/studio-api/format';
import type { Folder } from '@/features/studio-api/types';
import { FOLDER_NAME_MAX } from '@/features/studio-events/limits';
import { NameDialog } from '@/features/studio-events/name-dialog';
import { useDeleteFolder, useUpdateFolder } from '@/features/studio-events/queries';

type OpenDialog = 'publish' | 'rename' | 'delete' | null;

export function FolderRow({ folder }: { folder: Folder }) {
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const update = useUpdateFolder(folder.event_id, folder.id);
  const remove = useDeleteFolder(folder.event_id);
  const isPublic = folder.visibility === 'public';
  const base = `/studio/events/${folder.event_id}`;

  function changeVisibility(visibility: Folder['visibility']) {
    update.mutate(
      { visibility },
      {
        onSuccess: () => {
          setDialog(null);
          toast.success(`“${folder.name}” is now ${visibility}.`);
        },
        onError: (error) => toast.error(errorText(error)),
      },
    );
  }

  return (
    <li className="flex flex-col gap-3 p-stack">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-bold break-words">{folder.name}</h3>
          <p className="text-muted-foreground">{plural(folder.photo_count, 'photo')}</p>
        </div>
        {isPublic ? <PublicBadge /> : <PrivateBadge />}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex min-h-control-sm cursor-pointer items-center gap-3">
          <Switch
            checked={isPublic}
            disabled={update.isPending}
            // Opening a folder to guests is confirmed first; closing it is immediate.
            onCheckedChange={(checked) =>
              checked ? setDialog('publish') : changeVisibility('private')
            }
          />
          <span>
            Guests can see it<span className="sr-only">: {folder.name}</span>
          </span>
        </label>
        <div className="flex flex-wrap gap-2">
          <Link
            href={`${base}/upload?folder=${folder.id}`}
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
            aria-label={`Upload to ${folder.name}`}
          >
            <UploadIcon aria-hidden="true" data-icon="inline-start" className="hidden sm:block" />
            Upload
          </Link>
          <Link
            href={`${base}/photos?folder=${folder.id}`}
            className={buttonVariants({ variant: 'secondary', size: 'sm' })}
            aria-label={`Photos in ${folder.name}`}
          >
            <ImagesIcon aria-hidden="true" data-icon="inline-start" className="hidden sm:block" />
            Photos
          </Link>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Rename ${folder.name}`}
            onClick={() => {
              update.reset();
              setDialog('rename');
            }}
          >
            <PencilIcon aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${folder.name}`}
            disabled={folder.photo_count > 0}
            title={folder.photo_count > 0 ? 'Only an empty folder can be deleted' : undefined}
            onClick={() => setDialog('delete')}
          >
            <Trash2Icon aria-hidden="true" />
          </Button>
        </div>
      </div>
      <ConfirmDialog
        open={dialog === 'publish'}
        title={`Make “${folder.name}” public?`}
        description={`Guests will be able to see and download ${
          folder.photo_count === 0
            ? 'everything you upload to it'
            : `its ${plural(folder.photo_count, 'photo')}, and anything you upload to it later,`
        } without the unlock code. With browsing off, each guest sees only the photos their selfie finds.`}
        confirmLabel="Make public"
        pending={update.isPending}
        onConfirm={() => changeVisibility('public')}
        onClose={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog === 'delete'}
        title={`Delete “${folder.name}”?`}
        description="The folder is empty. This cannot be undone."
        confirmLabel="Delete folder"
        destructive
        pending={remove.isPending}
        onConfirm={() =>
          remove.mutate(folder.id, {
            onError: (error) => toast.error(errorText(error)),
            onSettled: () => setDialog(null),
          })
        }
        onClose={() => setDialog(null)}
      />
      {dialog === 'rename' ? (
        <NameDialog
          title="Rename folder"
          nameLabel="Folder name"
          nameMaxLength={FOLDER_NAME_MAX}
          initial={{ name: folder.name, date: '' }}
          submitLabel="Save name"
          pending={update.isPending}
          error={update.error}
          onClose={() => setDialog(null)}
          onSubmit={({ name }) => update.mutate({ name }, { onSuccess: () => setDialog(null) })}
        />
      ) : null}
    </li>
  );
}
