import { BarList } from '@/components/studio/bar-list';
import { formatCount, formatPercent } from '@/features/studio-api/format';
import type { Stats } from '@/features/studio-api/types';

const STAGES: { key: keyof Stats['funnel']; label: string }[] = [
  { key: 'opened', label: 'Opened the link' },
  { key: 'entered', label: 'Entered' },
  { key: 'consented', label: 'Gave consent' },
  { key: 'searched', label: 'Sent a selfie' },
  { key: 'matched', label: 'Found photos' },
  { key: 'downloaded', label: 'Downloaded' },
];

export function Funnel({ funnel }: { funnel: Stats['funnel'] }) {
  const opened = funnel.opened;
  const rows = STAGES.map(({ key, label }, index) => {
    const value = funnel[key];
    const share = formatPercent({ numerator: value, denominator: opened });
    return {
      label,
      value,
      text: formatCount(value),
      detail:
        index === 0 || share === null
          ? undefined
          : `${share} of those who opened: ${formatCount(value)} of ${formatCount(opened)}`,
    };
  });
  return <BarList rows={rows} max={opened} />;
}
