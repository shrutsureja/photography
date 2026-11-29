'use client';

import { useEffect, useState } from 'react';

import { ControlsSection } from '@/app/design/_components/controls';
import { FeedbackSection } from '@/app/design/_components/feedback';
import { FoundationsSection } from '@/app/design/_components/foundations';
import { PhotosSection } from '@/app/design/_components/photos';
import { Button } from '@/components/ui/button';
import { EVENT_THEMES, resolveTheme, type ThemeKey } from '@/styles/themes/registry';

const THEMES = ['system', 'light', 'dark'] as const;
const DENSITIES = ['guest', 'studio'] as const;
type Theme = (typeof THEMES)[number];
type Density = (typeof DENSITIES)[number];

function Choice<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly T[];
  value: T;
  onChange: (next: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-1">
      <span className="mr-1 text-sm text-muted-foreground">{label}</span>
      {options.map((option) => (
        <Button
          key={option}
          size="sm"
          variant={option === value ? 'default' : 'secondary'}
          aria-pressed={option === value}
          className="capitalize"
          onClick={() => onChange(option)}
        >
          {option}
        </Button>
      ))}
    </div>
  );
}

export function DesignPage() {
  const [theme, setTheme] = useState<Theme>('system');
  const [density, setDensity] = useState<Density>('guest');
  const [eventTheme, setEventTheme] = useState<ThemeKey>('classic');

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'system') delete root.dataset.theme;
    else root.dataset.theme = theme;
    return () => {
      delete root.dataset.theme;
    };
  }, [theme]);

  return (
    <div
      data-guest-root
      data-theme={eventTheme}
      data-surface={density === 'studio' ? 'studio' : undefined}
      className="mx-auto flex max-w-5xl flex-col gap-section px-gutter pb-16"
    >
      <header className="top-0 z-10 flex flex-col gap-2 border-b bg-background py-3 sm:sticky">
        <h1 className="text-2xl font-extrabold">Design system</h1>
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          <Choice label="Theme" options={THEMES} value={theme} onChange={setTheme} />
          <Choice label="Density" options={DENSITIES} value={density} onChange={setDensity} />
          <Choice
            label="Event theme"
            options={EVENT_THEMES.map(({ key }) => key)}
            value={eventTheme}
            onChange={(key) => setEventTheme(resolveTheme(key).key)}
          />
        </div>
        <p className="text-sm text-muted-foreground md:hidden">
          Studio density starts at 768px. Phones always get the guest sizes.
        </p>
      </header>
      <main className="flex flex-col gap-section">
        <FoundationsSection />
        <ControlsSection />
        <FeedbackSection />
        <PhotosSection />
      </main>
    </div>
  );
}
