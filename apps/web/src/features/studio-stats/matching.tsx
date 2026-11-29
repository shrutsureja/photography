import { BarList } from '@/components/studio/bar-list';
import { StatGrid, StatTile } from '@/components/studio/stat-tile';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  formatCount,
  formatMilliseconds,
  formatPercent,
  formatPercentile,
} from '@/features/studio-api/format';
import type { Percentiles, Stats } from '@/features/studio-api/types';
import { RateTile } from '@/features/studio-stats/ratio-tile';

const REASONS: { key: keyof Stats['matching']['rejections']; label: string }[] = [
  { key: 'no_face', label: 'No face' },
  { key: 'multiple_faces', label: 'More than one face' },
  { key: 'face_too_small', label: 'Face too small' },
  { key: 'unreadable', label: 'Unreadable file' },
];

function TimeTile({ label, times }: { label: string; times: Percentiles }) {
  return (
    <StatTile
      label={`${label}, half within`}
      value={formatPercentile(times, 'p50', formatMilliseconds)}
      detail={`95% within ${formatPercentile(times, 'p95', formatMilliseconds)}`}
    />
  );
}

export function Matching({ matching }: { matching: Stats['matching'] }) {
  const { rejections, rejected } = matching;
  return (
    <div className="flex flex-col gap-stack">
      <StatGrid>
        <StatTile label="Searches completed" value={formatCount(matching.searches)} />
        <RateTile label="No match" ratio={matching.zero_match} unit="searches" />
        <RateTile label="Marked “not me”" ratio={matching.not_me} unit="matched photos" />
        <StatTile
          label="“Photos are missing” reports"
          value={formatCount(matching.missing_photos_reports)}
        />
        <RateTile label="Selfies rejected" ratio={rejected} unit="selfies" />
        <TimeTile label="Search time" times={matching.search_ms} />
        <TimeTile label="Reading the selfie" times={matching.embed_ms} />
        <TimeTile label="Finding matches" times={matching.query_ms} />
      </StatGrid>
      <Card>
        <CardHeader>
          <CardTitle>
            <h3>Why selfies were rejected</h3>
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {rejected.numerator === 0 ? (
            <p className="text-muted-foreground">No selfie has been rejected.</p>
          ) : (
            <BarList
              rows={REASONS.map(({ key, label }) => {
                const value = rejections[key];
                const share = formatPercent({ numerator: value, denominator: rejected.numerator });
                return {
                  label,
                  value,
                  text: formatCount(value),
                  detail: `${share} of rejected: ${formatCount(value)} of ${formatCount(rejected.numerator)}`,
                };
              })}
            />
          )}
          <p className="text-sm text-muted-foreground">
            Sent without consent, not counted above: {formatCount(rejections.consent_required)}
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
