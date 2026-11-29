import { BarList } from '@/components/studio/bar-list';
import { StatGrid, StatTile } from '@/components/studio/stat-tile';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  formatBytes,
  formatCount,
  formatPercent,
  formatPercentile,
  formatSeconds,
} from '@/features/studio-api/format';
import type { Stats } from '@/features/studio-api/types';
import { AverageTile } from '@/features/studio-stats/ratio-tile';

export function Cost({ cost }: { cost: Stats['cost'] }) {
  const stored = cost.bytes_original + cost.bytes_preview + cost.bytes_thumb;
  const parts = [
    { label: 'Originals', value: cost.bytes_original },
    { label: 'Previews', value: cost.bytes_preview },
    { label: 'Thumbnails', value: cost.bytes_thumb },
  ];

  return (
    <div className="flex flex-col gap-stack">
      <Card className="lg:max-w-xl">
        <CardHeader>
          <CardTitle>
            <h3>Stored: {formatBytes(stored)}</h3>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <BarList
            rows={parts.map(({ label, value }) => ({
              label,
              value,
              text: formatBytes(value),
              detail:
                stored === 0
                  ? undefined
                  : `${formatPercent({ numerator: value, denominator: stored })} of storage: ${formatBytes(value)} of ${formatBytes(stored)}`,
            }))}
          />
        </CardContent>
      </Card>
      <StatGrid>
        <AverageTile
          label="Stored per ready photo"
          ratio={cost.bytes_per_photo}
          format={formatBytes}
          unit="ready photos"
        />
        <AverageTile
          label="Face table per face (all events)"
          ratio={cost.faces_table_bytes_per_row}
          format={formatBytes}
          unit="faces"
        />
        <AverageTile
          label="Processor time per photo"
          ratio={cost.cpu_seconds_per_photo}
          format={formatSeconds}
          unit="photos"
        />
        <StatTile
          label="Upload to searchable, half within"
          value={formatPercentile(cost.upload_to_searchable_seconds, 'p50', formatSeconds)}
          detail={`95% within ${formatPercentile(cost.upload_to_searchable_seconds, 'p95', formatSeconds)}`}
        />
        <StatTile
          label="Single downloads"
          value={formatCount(cost.downloads)}
          detail={`${formatBytes(cost.download_bytes)} in total`}
        />
        <StatTile
          label="ZIP downloads ready"
          value={formatCount(cost.zips_ready)}
          detail={`${formatCount(cost.zips_ready)} of ${formatCount(cost.zip_requests)} requested · ${formatBytes(cost.zip_bytes)}`}
        />
      </StatGrid>
    </div>
  );
}
