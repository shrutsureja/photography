// @vitest-environment node
import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { contrast, declarations, NON_TEXT_PAIRS, parseCss, ruleBody, TEXT_PAIRS } from './contrast';

const css = parseCss(readFileSync(new URL('./tokens.css', import.meta.url), 'utf8'));

const light = declarations(ruleBody(css, ':root'));
const darkBySystem = declarations(ruleBody(css, ":root:not([data-theme='light'])"));
const darkByChoice = declarations(ruleBody(css, ":root[data-theme='dark']"));
const dark = new Map([...light, ...darkByChoice]);

describe('design tokens', () => {
  it('keeps the two dark blocks identical', () => {
    expect(Object.fromEntries(darkBySystem)).toEqual(Object.fromEntries(darkByChoice));
  });

  it('gives every light colour a dark value', () => {
    const colours = [...light].filter(([, value]) => /^(#|rgb)/.test(value)).map(([name]) => name);
    expect(colours.filter((name) => !darkByChoice.has(name))).toEqual([]);
  });

  describe.each([
    ['light', light],
    ['dark', dark],
  ])('%s theme contrast', (_name, theme) => {
    it.each(TEXT_PAIRS)('%s on %s is at least 4.5:1', (text, ground) => {
      expect(contrast(theme, text, ground)).toBeGreaterThanOrEqual(4.5);
    });

    it.each(NON_TEXT_PAIRS)('%s against %s is at least 3:1', (mark, ground) => {
      expect(contrast(theme, mark, ground)).toBeGreaterThanOrEqual(3);
    });
  });
});
