import { StatTile } from '@/components/studio/stat-tile';
import { formatCount, formatPercent, NO_DATA } from '@/features/studio-api/format';
import type { Ratio } from '@/features/studio-api/types';

/** A rate, always with the numbers it comes from. */
export function RateTile({ label, ratio, unit }: { label: string; ratio: Ratio; unit: string }) {
  return (
    <StatTile
      label={label}
      value={formatPercent(ratio) ?? NO_DATA}
      detail={`${formatCount(ratio.numerator)} of ${formatCount(ratio.denominator)} ${unit}`}
    />
  );
}

/** A "per one" average, always with the total and the count it was divided by. */
export function AverageTile({
  label,
  ratio,
  format,
  unit,
}: {
  label: string;
  ratio: Ratio;
  format: (value: number) => string;
  /** What the denominator counts. */
  unit: string;
}) {
  const { numerator, denominator } = ratio;
  return (
    <StatTile
      label={label}
      value={denominator === 0 ? NO_DATA : format(numerator / denominator)}
      detail={`${format(numerator)} over ${formatCount(denominator)} ${unit}`}
    />
  );
}
