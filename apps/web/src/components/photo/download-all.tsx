'use client';

import { ClockIcon, DownloadIcon, TriangleAlertIcon } from 'lucide-react';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Field, FieldContent, FieldDescription, FieldLabel } from '@/components/ui/field';
import { Progress, ProgressLabel } from '@/components/ui/progress';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Spinner } from '@/components/ui/spinner';

/** Phone size is the preview image: far smaller, and the default (docs/decisions.md). */
export type DownloadSize = 'phone' | 'original';

export interface DownloadPart {
  id: string;
  bytes: number;
  photoCount: number;
}

/** The life of one ZIP build. The server owns it; the screen polls and renders it. */
export type DownloadAllState =
  | { status: 'idle' }
  /** `place` counts from 1: the number of builds ahead is place - 1. */
  | { status: 'queued'; place: number }
  | { status: 'building'; percent: number | null }
  | { status: 'ready'; parts: readonly DownloadPart[] }
  | { status: 'failed' }
  | { status: 'expired' };

export interface DownloadAllProps {
  state: DownloadAllState;
  photoCount: number | undefined;
  size: DownloadSize;
  onSizeChange: (size: DownloadSize) => void;
  /** Starts a build, also after a failure or an expiry. */
  onStart: () => void;
  /** The caller asks the API for a fresh URL and uses it at once. */
  onDownloadPart: (partId: string) => void;
  /** True while the start request is on its way. */
  isStarting?: boolean;
  /** The part whose link is being fetched. */
  busyPartId?: string | null;
  /** From a ready ZIP back to the choice of size. */
  onReset?: () => void;
}

const SIZES: readonly { value: DownloadSize; label: string; hint: string }[] = [
  { value: 'phone', label: 'Phone size', hint: 'Smaller and quicker. Good for sharing.' },
  { value: 'original', label: 'Original', hint: 'Full quality. Large, use Wi-Fi.' },
];

const MEGABYTE = 1024 * 1024;

export function formatBytes(bytes: number): string {
  const megabytes = bytes / MEGABYTE;
  if (megabytes >= 1024) return `${(megabytes / 1024).toFixed(1)} GB`;
  return `${Math.max(1, Math.round(megabytes))} MB`;
}

function idleLabel(photoCount: number | undefined): string {
  return photoCount === undefined ? 'Download all photos' : `Download all ${photoCount} photos`;
}

function StartButton({ label, isStarting, onStart }: { label: string; isStarting: boolean; onStart: () => void }) {
  return (
    <Button size="lg" disabled={isStarting} onClick={onStart}>
      {isStarting ? (
        <Spinner data-icon="inline-start" />
      ) : (
        <DownloadIcon aria-hidden="true" data-icon="inline-start" />
      )}
      {isStarting ? 'Starting' : label}
    </Button>
  );
}

export function DownloadAll({
  state,
  photoCount,
  size,
  onSizeChange,
  onStart,
  onDownloadPart,
  isStarting = false,
  busyPartId = null,
  onReset,
}: DownloadAllProps) {
  if (state.status === 'queued' || state.status === 'building') {
    const isQueued = state.status === 'queued';
    return (
      <div role="status" className="flex flex-col gap-stack">
        <div className="flex items-center gap-3">
          {isQueued ? <ClockIcon aria-hidden="true" className="size-6" /> : <Spinner className="size-6" />}
          <p className="font-bold">
            {isQueued
              ? state.place > 1
                ? `Waiting in line: number ${state.place}`
                : 'You are next in line'
              : 'Making your ZIP'}
          </p>
        </div>
        {state.status === 'building' ? (
          <Progress value={state.percent} aria-label="ZIP progress">
            <ProgressLabel>{state.percent === null ? 'Working' : `${state.percent}%`}</ProgressLabel>
          </Progress>
        ) : null}
        <p className="text-muted-foreground">
          You can close this and keep looking. Come back to download it.
        </p>
      </div>
    );
  }

  if (state.status === 'ready') {
    return (
      <div className="flex flex-col gap-stack">
        <p className="font-bold">
          {state.parts.length === 1 ? 'Your ZIP is ready' : `Your ${state.parts.length} ZIP files are ready`}
        </p>
        <ul className="flex flex-col gap-2">
          {state.parts.map((part, index) => (
            <li key={part.id}>
              <Button
                size="lg"
                variant={index === 0 ? 'default' : 'outline'}
                className="w-full justify-between"
                disabled={busyPartId === part.id}
                onClick={() => onDownloadPart(part.id)}
              >
                <span className="flex items-center gap-2">
                  {busyPartId === part.id ? <Spinner /> : <DownloadIcon aria-hidden="true" />}
                  {state.parts.length === 1 ? 'Download' : `Part ${index + 1}`}
                </span>
                <span className="text-body">
                  {part.photoCount} photos · {formatBytes(part.bytes)}
                </span>
              </Button>
            </li>
          ))}
        </ul>
        {onReset ? (
          <Button variant="ghost" onClick={onReset}>
            Make another ZIP
          </Button>
        ) : null}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-stack">
      {state.status === 'failed' ? (
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden="true" />
          <AlertTitle>The ZIP could not be made</AlertTitle>
          <AlertDescription>Try again. You can still download photos one at a time.</AlertDescription>
        </Alert>
      ) : null}
      {state.status === 'expired' ? (
        <Alert variant="warning">
          <ClockIcon aria-hidden="true" />
          <AlertTitle>That ZIP has expired</AlertTitle>
          <AlertDescription>Make a new one. It uses your photos as they are now.</AlertDescription>
        </Alert>
      ) : null}
      <RadioGroup
        aria-label="Photo size"
        value={size}
        onValueChange={(value) => onSizeChange(value === 'original' ? 'original' : 'phone')}
      >
        {SIZES.map((option) => (
          <FieldLabel key={option.value} htmlFor={`download-${option.value}`}>
            <Field orientation="horizontal">
              <RadioGroupItem id={`download-${option.value}`} value={option.value} />
              <FieldContent>
                <span className="font-bold">{option.label}</span>
                <FieldDescription>{option.hint}</FieldDescription>
              </FieldContent>
            </Field>
          </FieldLabel>
        ))}
      </RadioGroup>
      <StartButton
        label={state.status === 'idle' ? idleLabel(photoCount) : 'Make the ZIP again'}
        isStarting={isStarting}
        onStart={onStart}
      />
    </div>
  );
}
