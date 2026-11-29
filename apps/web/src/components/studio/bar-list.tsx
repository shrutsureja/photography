import type { ReactNode } from 'react';

export interface BarRow {
  label: string;
  value: number;
  /** The value as text, shown beside the label. */
  text: string;
  /** What the value is a share of, with both numbers. */
  detail?: ReactNode;
}

/**
 * One series as horizontal bars from a common baseline. Every value is written out, so the bars
 * only add the comparison: nothing depends on colour or hover.
 */
export function BarList({ rows, max }: { rows: BarRow[]; max?: number }) {
  const top = Math.max(max ?? 0, ...rows.map((row) => row.value), 1);
  return (
    <ul className="flex flex-col gap-3">
      {rows.map((row) => (
        <li key={row.label} className="flex flex-col gap-1">
          <span className="flex items-baseline justify-between gap-3">
            <span>{row.label}</span>
            <span className="font-bold tabular-nums">{row.text}</span>
          </span>
          <span aria-hidden="true" className="flex border-l-2 border-input">
            <span
              className="block h-3 rounded-r-sm bg-primary"
              style={{ width: `${(row.value / top) * 100}%` }}
            />
          </span>
          {row.detail ? <span className="text-sm text-muted-foreground">{row.detail}</span> : null}
        </li>
      ))}
    </ul>
  );
}
