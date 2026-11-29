// @vitest-environment node
import { readdirSync, readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { contrast, declarations, NON_TEXT_PAIRS, parseCss, ruleBody, TEXT_PAIRS } from '../contrast';

import { DEFAULT_THEME_KEY, EVENT_THEMES, resolveTheme } from './registry';

const read = (path: string) => parseCss(readFileSync(new URL(path, import.meta.url), 'utf8'));

const base = read('../tokens.css');
const light = declarations(ruleBody(base, ':root'));
const dark = declarations(ruleBody(base, ":root[data-theme='dark']"));
const baseColours = [...light].filter(([, value]) => /^(#|rgb)/.test(value)).map(([name]) => name);

function overrides(key: string): Map<string, string> {
  const selector =
    key === DEFAULT_THEME_KEY
      ? `[data-theme='${key}']`
      : `:root:has([data-guest-root][data-theme='${key}'])`;
  return declarations(ruleBody(read(`./${key}.css`), selector));
}

/** Each look a guest can see: classic follows light and dark, the others have one. */
const LOOKS = EVENT_THEMES.flatMap(({ key }): [string, Map<string, string>][] =>
  key === DEFAULT_THEME_KEY
    ? [
        [`${key} light`, new Map([...light, ...overrides(key)])],
        [`${key} dark`, new Map([...light, ...dark, ...overrides(key)])],
      ]
    : [[key, new Map([...light, ...overrides(key)])]],
);

describe('event themes', () => {
  it('has one token file per registered theme, all imported', () => {
    const files = readdirSync(new URL('.', import.meta.url))
      .filter((name) => name.endsWith('.css') && name !== 'index.css')
      .sort();
    const keys = EVENT_THEMES.map(({ key }) => `${key}.css`).sort();
    expect(files).toEqual(keys);
    const index = read('./index.css');
    expect(keys.filter((file) => !index.includes(`'./${file}'`))).toEqual([]);
  });

  it.each(['neon', '', null, undefined, 'toString'])('falls back to classic for %j', (key) => {
    expect(resolveTheme(key).key).toBe('classic');
  });

  it('keeps a known key', () => {
    expect(resolveTheme('evening').coverLayout).toBe('full');
  });

  // A colour left out would leak through from the base, including its dark values.
  it.each(EVENT_THEMES.filter(({ key }) => key !== DEFAULT_THEME_KEY))(
    '$key sets every colour',
    ({ key }) => {
      const own = overrides(key);
      expect(baseColours.filter((name) => !own.has(name))).toEqual([]);
    },
  );

  describe.each(LOOKS)('%s contrast', (_name, tokens) => {
    it.each(TEXT_PAIRS)('%s on %s is at least 4.5:1', (text, ground) => {
      expect(contrast(tokens, text, ground)).toBeGreaterThanOrEqual(4.5);
    });

    it.each(NON_TEXT_PAIRS)('%s against %s is at least 3:1', (mark, ground) => {
      expect(contrast(tokens, mark, ground)).toBeGreaterThanOrEqual(3);
    });
  });
});
