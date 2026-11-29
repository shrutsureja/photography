const EVENT_DATE = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  // The API sends a calendar date: formatting it in a local zone could move it a day.
  timeZone: 'UTC',
});
const COUNT = new Intl.NumberFormat('en-US');

/** `2026-12-01` as `1 December 2026`. */
export function formatEventDate(date: string): string {
  const parsed = new Date(`${date}T00:00:00Z`);
  return Number.isNaN(parsed.getTime()) ? date : EVENT_DATE.format(parsed);
}

export function formatPhotoCount(count: number): string {
  return `${COUNT.format(count)} ${count === 1 ? 'photo' : 'photos'}`;
}
