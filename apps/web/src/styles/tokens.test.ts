// @vitest-environment node
import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

const css = readFileSync(new URL('./tokens.css', import.meta.url), 'utf8').replace(
  /\/\*[\s\S]*?\*\//g,
  '',
);

function declarations(block: string): Map<string, string> {
  return new Map(
    [...block.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((match) => [match[1]!, match[2]!.trim()]),
  );
}

/** The body of the first rule that opens with exactly this selector. */
function ruleBody(selector: string): string {
  const start = css.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`No rule for ${selector}`);
  return css.slice(css.indexOf('{', start) + 1, css.indexOf('}', start));
}

const light = declarations(ruleBody(':root'));
const darkBySystem = declarations(ruleBody(":root:not([data-theme='light'])"));
const darkByChoice = declarations(ruleBody(":root[data-theme='dark']"));
const dark = new Map([...light, ...darkByChoice]);

function luminance(hex: string): number {
  const match = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!match) throw new Error(`Contrast pairs must be six digit hex colours, got ${hex}`);
  const [red, green, blue] = match.slice(1).map((channel) => {
    const value = Number.parseInt(channel, 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red! + 0.7152 * green! + 0.0722 * blue!;
}

function contrast(theme: Map<string, string>, first: string, second: string): number {
  const [low, high] = [first, second]
    .map((name) => {
      const value = theme.get(name);
      if (!value) throw new Error(`Missing token --${name}`);
      return luminance(value);
    })
    .sort((a, b) => a - b);
  return (high! + 0.05) / (low! + 0.05);
}

/** [text, ground]: WCAG AA for normal text. */
const TEXT_PAIRS = [
  ['foreground', 'background'],
  ['foreground', 'card'],
  ['foreground', 'muted'],
  ['card-foreground', 'card'],
  ['popover-foreground', 'popover'],
  ['muted-foreground', 'background'],
  ['muted-foreground', 'card'],
  ['muted-foreground', 'popover'],
  ['muted-foreground', 'muted'],
  ['primary-foreground', 'primary'],
  ['primary-foreground', 'primary-hover'],
  ['primary', 'background'],
  ['primary', 'card'],
  ['primary-hover', 'background'],
  ['secondary-foreground', 'secondary'],
  ['secondary-foreground', 'secondary-hover'],
  ['accent-foreground', 'accent'],
  ['destructive-foreground', 'destructive'],
  ['destructive-foreground', 'destructive-hover'],
  ['destructive', 'destructive-soft'],
  ['destructive', 'background'],
  ['destructive', 'card'],
  ['destructive', 'popover'],
  ['foreground', 'destructive-soft'],
  ['success', 'success-soft'],
  ['foreground', 'success-soft'],
  ['warning', 'warning-soft'],
  ['foreground', 'warning-soft'],
  ['stage-foreground', 'stage'],
  ['stage-muted-foreground', 'stage'],
  ['stage', 'stage-foreground'],
  ['stage', 'stage-muted-foreground'],
] as const;

/** Control boundaries and focus rings: 3:1 against what surrounds them. */
const NON_TEXT_PAIRS = [
  ['input', 'background'],
  ['input', 'card'],
  ['input', 'popover'],
  ['ring', 'background'],
  ['ring', 'card'],
  ['ring', 'popover'],
  ['stage-foreground', 'stage'],
  ['primary', 'muted'],
] as const;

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
