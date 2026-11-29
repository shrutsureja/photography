import { StatGrid, StatTile } from '@/components/studio/stat-tile';
import { PHOTO_STATUS_LOOK } from '@/components/studio/status-badges';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { formatCount, formatDecimal } from '@/features/studio-api/format';
import type { PhotoStatus, Stats } from '@/features/studio-api/types';
import { AverageTile } from '@/features/studio-stats/ratio-tile';

const STATUSES: PhotoStatus[] = ['ready', 'processing', 'uploaded', 'failed', 'pending_upload'];

export function Library({ library }: { library: Stats['library'] }) {
  const count = (status: PhotoStatus, visibility: 'public' | 'private') =>
    library.photos.find((row) => row.status === status && row.visibility === visibility)?.count ?? 0;
  const total = library.photos.reduce((sum, row) => sum + row.count, 0);

  return (
    <div className="flex flex-col gap-stack">
      <StatGrid>
        <StatTile label="Photos" value={formatCount(total)} />
        <StatTile label="Faces found" value={formatCount(library.faces)} />
        <AverageTile
          label="Faces per ready photo"
          ratio={library.faces_per_photo}
          format={(value) => formatDecimal(value, 2)}
          unit="ready photos"
        />
      </StatGrid>
      <Card className="lg:max-w-xl">
        <CardHeader>
          <CardTitle>
            <h3>Photos by state and folder</h3>
          </CardTitle>
        </CardHeader>
        <CardContent>
          {/* Three narrow columns: it fits a phone as a table. */}
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>State</TableHead>
                <TableHead className="text-right">Public</TableHead>
                <TableHead className="text-right">Private</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {STATUSES.map((status) => (
                <TableRow key={status}>
                  <TableCell>{PHOTO_STATUS_LOOK[status].label}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {formatCount(count(status, 'public'))}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {formatCount(count(status, 'private'))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
