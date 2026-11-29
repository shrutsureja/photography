'use client';

import { CheckIcon } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { PageBody, PageHeader } from '@/components/studio/page';
import { Button } from '@/components/ui/button';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Spinner } from '@/components/ui/spinner';
import { errorText } from '@/features/studio-api/errors';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { useUpdateEvent } from '@/features/studio-events/queries';
import { PhonePreview } from '@/features/studio-theme/phone-preview';
import { EVENT_THEMES, isThemeKey, resolveTheme, type ThemeKey } from '@/styles/themes/registry';

const SWATCHES = ['bg-hero', 'bg-cta', 'bg-art-1', 'bg-art-3'] as const;

export function ThemeScreen() {
  const event = useCurrentEvent();
  const update = useUpdateEvent(event.id);
  const saved = resolveTheme(event.theme).key;
  const [choice, setChoice] = useState<ThemeKey | null>(null);
  const picked = resolveTheme(choice ?? saved);

  function save() {
    update.mutate(
      { theme: picked.key },
      {
        onSuccess: () => {
          setChoice(null);
          toast.success(`Guests now see the ${picked.name} theme.`);
        },
        onError: (error) => toast.error(errorText(error)),
      },
    );
  }

  return (
    <PageBody
      action={
        <Button size="lg" disabled={picked.key === saved || update.isPending} onClick={save}>
          {update.isPending ? (
            <Spinner data-icon="inline-start" />
          ) : (
            <CheckIcon aria-hidden="true" data-icon="inline-start" />
          )}
          {picked.key === saved ? `Using ${picked.name}` : `Use ${picked.name}`}
        </Button>
      }
    >
      <PageHeader title="Theme" description="Guests see this look. The studio stays the same." />
      <div className="grid items-start gap-section lg:grid-cols-2">
        <RadioGroup
          aria-label="Event theme"
          value={picked.key}
          onValueChange={(value) => {
            if (typeof value === 'string' && isThemeKey(value)) setChoice(value);
          }}
          className="grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-1"
        >
          {EVENT_THEMES.map((theme) => (
            <label
              key={theme.key}
              className="flex cursor-pointer items-center gap-3 rounded-surface border bg-card p-3 has-data-checked:border-primary has-data-checked:bg-accent"
            >
              <span
                data-theme={theme.key}
                aria-hidden="true"
                className="grid size-12 shrink-0 grid-cols-2 overflow-hidden rounded-md border"
              >
                {SWATCHES.map((swatch) => (
                  <span key={swatch} className={swatch} />
                ))}
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="font-bold">
                  {theme.name}
                  {theme.key === saved ? <span className="font-normal"> · in use</span> : null}
                </span>
                <span className="text-sm text-muted-foreground">{theme.description}</span>
              </span>
              <RadioGroupItem value={theme.key} />
            </label>
          ))}
        </RadioGroup>
        <div className="flex flex-col lg:sticky lg:top-6">
          <PhonePreview theme={picked} eventName={event.name} eventDate={event.event_date} />
        </div>
      </div>
    </PageBody>
  );
}
