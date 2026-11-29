'use client';

import { type FormEvent, useState } from 'react';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Spinner } from '@/components/ui/spinner';
import { errorText } from '@/features/studio-api/errors';

export interface NameDialogValues {
  name: string;
  date: string;
}

export interface NameDialogProps {
  title: string;
  description?: string;
  nameLabel: string;
  nameMaxLength: number;
  /** Give a label to also ask for a date. */
  dateLabel?: string;
  initial?: NameDialogValues;
  submitLabel: string;
  pending: boolean;
  error: Error | null;
  onSubmit: (values: NameDialogValues) => void;
  onClose: () => void;
}

/** Create or rename: a name, and for events a date. Mount it only while it is open. */
export function NameDialog({
  title,
  description,
  nameLabel,
  nameMaxLength,
  dateLabel,
  initial = { name: '', date: '' },
  submitLabel,
  pending,
  error,
  onSubmit,
  onClose,
}: NameDialogProps) {
  const [name, setName] = useState(initial.name);
  const [date, setDate] = useState(initial.date);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    onSubmit({ name: name.trim(), date });
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description ? <DialogDescription>{description}</DialogDescription> : null}
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-stack">
          <FieldGroup>
            <Field data-invalid={error !== null || undefined}>
              <FieldLabel htmlFor="dialog-name">{nameLabel}</FieldLabel>
              <Input
                id="dialog-name"
                required
                maxLength={nameMaxLength}
                autoComplete="off"
                value={name}
                onChange={(event) => setName(event.target.value)}
                aria-invalid={error !== null || undefined}
              />
              {error ? <FieldError>{errorText(error)}</FieldError> : null}
            </Field>
            {dateLabel ? (
              <Field>
                <FieldLabel htmlFor="dialog-date">{dateLabel}</FieldLabel>
                <Input
                  id="dialog-date"
                  type="date"
                  required
                  value={date}
                  onChange={(event) => setDate(event.target.value)}
                />
              </Field>
            ) : null}
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending ? <Spinner data-icon="inline-start" /> : null}
              {submitLabel}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
