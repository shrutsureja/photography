import { Block, Section } from '@/app/design/_components/layout';

/** Ground token and the text token that sits on it. */
const COLOR_PAIRS = [
  ['background', 'foreground'],
  ['background', 'muted-foreground'],
  ['card', 'card-foreground'],
  ['popover', 'popover-foreground'],
  ['muted', 'muted-foreground'],
  ['primary', 'primary-foreground'],
  ['primary-hover', 'primary-foreground'],
  ['secondary', 'secondary-foreground'],
  ['accent', 'accent-foreground'],
  ['destructive', 'destructive-foreground'],
  ['destructive-soft', 'destructive'],
  ['success-soft', 'success'],
  ['warning-soft', 'warning'],
  ['stage', 'stage-foreground'],
  ['stage', 'stage-muted-foreground'],
] as const;

const LINE_TOKENS = ['border', 'input', 'ring', 'overlay'] as const;

const TYPE_STYLES = [
  ['text-3xl', 'text-3xl font-extrabold'],
  ['text-2xl', 'text-2xl font-extrabold'],
  ['text-xl', 'text-xl font-bold'],
  ['text-lg', 'text-lg font-bold'],
  ['text-base', 'text-base'],
  ['text-body', 'text-body'],
  ['text-sm', 'text-sm'],
  ['text-xs', 'text-xs'],
] as const;

const WEIGHTS = ['font-normal', 'font-semibold', 'font-bold', 'font-extrabold'] as const;

const SPACES = [
  ['1', 'w-1'],
  ['2', 'w-2'],
  ['3', 'w-3'],
  ['4', 'w-4'],
  ['6', 'w-6'],
  ['8', 'w-8'],
  ['12', 'w-12'],
  ['16', 'w-16'],
] as const;

const DENSITY_SPACES = [
  ['gutter', 'w-gutter'],
  ['stack', 'w-stack'],
  ['section', 'w-section'],
  ['control-sm', 'w-control-sm'],
  ['control', 'w-control'],
  ['control-lg', 'w-control-lg'],
] as const;

const RADII = ['rounded-sm', 'rounded-md', 'rounded-tile', 'rounded-control', 'rounded-surface', 'rounded-full'] as const;
const SHADOWS = ['shadow-raised', 'shadow-overlay'] as const;
const DURATIONS = [
  ['duration-fast', 'duration-fast'],
  ['duration-base', 'duration-base'],
  ['duration-slow', 'duration-slow'],
] as const;

function Bars({ items }: { items: readonly (readonly [string, string])[] }) {
  return (
    <ul className="flex flex-col gap-1">
      {items.map(([name, className]) => (
        <li key={name} className="flex items-center gap-3">
          <span className="w-24 shrink-0 text-sm text-muted-foreground">{name}</span>
          <span className={`h-3 rounded-sm bg-primary ${className}`} />
        </li>
      ))}
    </ul>
  );
}

export function FoundationsSection() {
  return (
    <Section title="Foundations">
      <Block title="Colour pairs">
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {COLOR_PAIRS.map(([ground, text]) => (
            <li
              key={`${ground}-${text}`}
              className="flex min-w-0 flex-col rounded-control border p-3"
              style={{ background: `var(--${ground})`, color: `var(--${text})` }}
            >
              <span className="truncate font-bold">{ground}</span>
              <span className="truncate text-sm">{text}</span>
            </li>
          ))}
        </ul>
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {LINE_TOKENS.map((token) => (
            <li key={token} className="flex items-center gap-2">
              <span className="size-8 shrink-0 rounded-md border" style={{ background: `var(--${token})` }} />
              <span className="text-sm">{token}</span>
            </li>
          ))}
        </ul>
      </Block>
      <Block title="Type">
        {TYPE_STYLES.map(([name, className]) => (
          <p key={name} className={className}>
            {name}: Find the photos you are in
          </p>
        ))}
        <div className="flex flex-wrap gap-4">
          {WEIGHTS.map((weight) => (
            <span key={weight} className={weight}>
              {weight}
            </span>
          ))}
        </div>
      </Block>
      <Block title="Spacing (4px steps)">
        <Bars items={SPACES} />
      </Block>
      <Block title="Density spacing">
        <Bars items={DENSITY_SPACES} />
      </Block>
      <Block title="Radius">
        <ul className="flex flex-wrap gap-3">
          {RADII.map((radius) => (
            <li key={radius} className="flex flex-col items-center gap-1">
              <span className={`size-16 border-2 border-primary bg-accent ${radius}`} />
              <span className="text-xs">{radius}</span>
            </li>
          ))}
          <li className="flex flex-col items-center gap-1">
            <span className="h-20 w-16 rounded-capture border-2 border-primary bg-accent" />
            <span className="text-xs">rounded-capture</span>
          </li>
        </ul>
      </Block>
      <Block title="Elevation">
        <div className="flex flex-wrap gap-6">
          {SHADOWS.map((shadow) => (
            <div key={shadow} className={`rounded-surface bg-card p-4 ${shadow}`}>
              {shadow}
            </div>
          ))}
        </div>
      </Block>
      <Block title="Motion (hover a block)">
        <div className="flex flex-wrap gap-3">
          {DURATIONS.map(([name, className]) => (
            <div
              key={name}
              className={`rounded-control bg-muted p-4 text-sm transition-colors ease-standard hover:bg-primary hover:text-primary-foreground ${className}`}
            >
              {name}
            </div>
          ))}
        </div>
      </Block>
    </Section>
  );
}
