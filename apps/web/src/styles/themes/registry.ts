/**
 * The event themes a photographer can pick. Colours, fonts and shapes live in the CSS file of the
 * same name; `data-theme={theme.key}` on any element previews it there.
 */
import type { components } from '@/lib/api/schema';

export type ThemeKey = components['schemas']['EventTheme'];

/** How the landing arranges the cover. A new theme picks one of these. */
export type CoverLayout = 'mosaic' | 'arch' | 'grid' | 'full' | 'framed';

export interface EventTheme {
  key: ThemeKey;
  name: string;
  description: string;
  coverLayout: CoverLayout;
}

/** Keyed by the API's theme ids, so a theme the API adds fails the type check until it has a look. */
const THEMES_BY_KEY: Record<ThemeKey, Omit<EventTheme, 'key'>> = {
  classic: {
    name: 'Classic',
    description: 'Calm and clear with a peacock accent. Follows light and dark.',
    coverLayout: 'mosaic',
  },
  festive: {
    name: 'Festive',
    description: 'Deep magenta and marigold with an arched cover.',
    coverLayout: 'arch',
  },
  minimal: {
    name: 'Minimal',
    description: 'Neutral grey and square edges that let the photos speak.',
    coverLayout: 'grid',
  },
  evening: {
    name: 'Evening',
    description: 'Night blue and warm gold for receptions.',
    coverLayout: 'full',
  },
  corporate: {
    name: 'Corporate',
    description: 'Clean white and blue with a framed cover.',
    coverLayout: 'framed',
  },
};

export const DEFAULT_THEME_KEY: ThemeKey = 'classic';

export function isThemeKey(key: string): key is ThemeKey {
  return Object.hasOwn(THEMES_BY_KEY, key);
}

/** An unknown or missing key gets the default look instead of an unstyled page. */
export function resolveTheme(key: string | null | undefined): EventTheme {
  const known = key && isThemeKey(key) ? key : DEFAULT_THEME_KEY;
  return { key: known, ...THEMES_BY_KEY[known] };
}

/** In the order a picker shows them. */
export const EVENT_THEMES: readonly EventTheme[] = Object.keys(THEMES_BY_KEY).map(resolveTheme);
