import {
  CircleCheckIcon,
  CircleDashedIcon,
  CircleXIcon,
  ClockIcon,
  EyeIcon,
  LoaderIcon,
  LockIcon,
  PencilLineIcon,
} from 'lucide-react';
import type { ComponentProps, ComponentType } from 'react';

import { Badge } from '@/components/ui/badge';
import type { PhotoStatus, StudioEvent } from '@/features/studio-api/types';

interface BadgeLook {
  label: string;
  variant: ComponentProps<typeof Badge>['variant'];
  icon: ComponentType<{ 'aria-hidden': 'true' }>;
}

export const PHOTO_STATUS_LOOK: Record<PhotoStatus, BadgeLook> = {
  pending_upload: { label: 'Not uploaded', variant: 'warning', icon: CircleDashedIcon },
  uploaded: { label: 'Waiting', variant: 'secondary', icon: ClockIcon },
  processing: { label: 'Processing', variant: 'default', icon: LoaderIcon },
  ready: { label: 'Ready', variant: 'success', icon: CircleCheckIcon },
  failed: { label: 'Failed', variant: 'destructive', icon: CircleXIcon },
};

function LookBadge({ look }: { look: BadgeLook }) {
  const Icon = look.icon;
  return (
    <Badge variant={look.variant}>
      <Icon aria-hidden="true" />
      {look.label}
    </Badge>
  );
}

export function PhotoStatusBadge({ status }: { status: PhotoStatus }) {
  return <LookBadge look={PHOTO_STATUS_LOOK[status]} />;
}

export function EventStatusBadge({ status }: { status: StudioEvent['status'] }) {
  const look: BadgeLook =
    status === 'published'
      ? { label: 'Published', variant: 'success', icon: EyeIcon }
      : { label: 'Draft', variant: 'secondary', icon: PencilLineIcon };
  return <LookBadge look={look} />;
}

export function PrivateBadge() {
  return <LookBadge look={{ label: 'Private', variant: 'secondary', icon: LockIcon }} />;
}

export function PublicBadge() {
  return <LookBadge look={{ label: 'Public', variant: 'default', icon: EyeIcon }} />;
}
