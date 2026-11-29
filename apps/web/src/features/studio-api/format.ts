import type { Percentiles, Ratio } from '@/features/studio-api/types';

const LOCALE = 'en-IN';
const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'] as const;
const BYTES_PER_UNIT = 1024;
const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;
const MS_PER_SECOND = 1000;
export const NO_DATA = 'No data';

export function formatCount(value: number): string {
  return value.toLocaleString(LOCALE);
}

export function formatDecimal(value: number, digits = 1): string {
  return value.toLocaleString(LOCALE, { maximumFractionDigits: digits });
}

export function formatBytes(bytes: number): string {
  let value = bytes;
  let unit = 0;
  while (value >= BYTES_PER_UNIT && unit < BYTE_UNITS.length - 1) {
    value /= BYTES_PER_UNIT;
    unit += 1;
  }
  return `${formatDecimal(value, value < 10 && unit > 0 ? 1 : 0)} ${BYTE_UNITS[unit]}`;
}

export function formatSeconds(seconds: number): string {
  if (seconds < SECONDS_PER_MINUTE) return `${formatDecimal(seconds, seconds < 10 ? 1 : 0)} s`;
  if (seconds < SECONDS_PER_HOUR) return `${Math.round(seconds / SECONDS_PER_MINUTE)} min`;
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  const minutes = Math.round((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  return minutes > 0 ? `${hours} h ${minutes} min` : `${hours} h`;
}

export function formatMilliseconds(ms: number): string {
  if (ms < MS_PER_SECOND) return `${Math.round(ms)} ms`;
  return formatSeconds(ms / MS_PER_SECOND);
}

export function formatDate(isoDate: string): string {
  // A date without a time is a calendar day: reading it as UTC keeps it from shifting.
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString(LOCALE, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

/** A share as a percentage, or null when there is nothing to divide by. */
export function formatPercent({ numerator, denominator }: Ratio): string | null {
  if (denominator === 0) return null;
  const percent = (numerator / denominator) * 100;
  return `${formatDecimal(percent, percent < 10 ? 1 : 0)}%`;
}

export function formatPercentile(
  percentiles: Percentiles,
  key: keyof Percentiles,
  format: (value: number) => string,
): string {
  const value = percentiles[key];
  return value === null ? NO_DATA : format(value);
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${formatCount(count)} ${count === 1 ? one : many}`;
}
