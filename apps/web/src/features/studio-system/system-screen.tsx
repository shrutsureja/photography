'use client';

import { CircleCheckIcon, RefreshCwIcon, TriangleAlertIcon } from 'lucide-react';

import { PageBody, PageHeader, SectionTitle } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { StatGrid, StatTile } from '@/components/studio/stat-tile';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import {
  formatBytes,
  formatCount,
  formatMilliseconds,
  formatPercentile,
  formatSeconds,
} from '@/features/studio-api/format';
import type { JobKind, OpsStatus } from '@/features/studio-api/types';
import { useOpsStatus } from '@/features/studio-system/queries';

const QUEUE_LABELS: Record<JobKind, string> = {
  process_photo: 'Photo processing',
  build_zip: 'ZIP downloads',
};
/** With work waiting this long, a worker is probably not running. */
const STUCK_AFTER_SECONDS = 10 * 60;
const LOW_DISK_BYTES = 5 * 1024 ** 3;

function problemsOf(status: OpsStatus): string[] {
  const problems: string[] = [];
  if ((status.oldest_job_age_seconds ?? 0) > STUCK_AFTER_SECONDS) {
    problems.push('A job has waited over 10 minutes: check that the workers are running.');
  }
  if (status.failures_last_hour > 0) {
    problems.push('Some jobs failed in the last hour: check the failed photos and the logs.');
  }
  if (status.disk_free_bytes < LOW_DISK_BYTES) problems.push('The server disk is nearly full.');
  return problems;
}

function Status({ status }: { status: OpsStatus }) {
  const problems = problemsOf(status);
  return (
    <>
      {problems.length > 0 ? (
        <Alert variant="warning">
          <TriangleAlertIcon aria-hidden="true" />
          <AlertTitle>Needs a look</AlertTitle>
          <AlertDescription>
            <ul>
              {problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      ) : (
        <Badge variant="success">
          <CircleCheckIcon aria-hidden="true" />
          No problems seen
        </Badge>
      )}
      <section className="flex flex-col gap-stack">
        <SectionTitle>Queues</SectionTitle>
        <StatGrid>
          {status.queues.map((queue) => (
            <StatTile
              key={queue.kind}
              label={`${QUEUE_LABELS[queue.kind]}, waiting`}
              value={formatCount(queue.queued)}
              detail={`${formatCount(queue.running)} running`}
            />
          ))}
          <StatTile
            label="Oldest unfinished job"
            value={
              status.oldest_job_age_seconds === null
                ? 'None'
                : formatSeconds(status.oldest_job_age_seconds)
            }
          />
          <StatTile label="Failed jobs, last hour" value={formatCount(status.failures_last_hour)} />
        </StatGrid>
      </section>
      <section className="flex flex-col gap-stack">
        <SectionTitle>Server</SectionTitle>
        <StatGrid>
          <StatTile
            label="API memory"
            value={status.memory_bytes === null ? 'Unknown' : formatBytes(status.memory_bytes)}
          />
          <StatTile label="Disk free" value={formatBytes(status.disk_free_bytes)} />
          <StatTile
            label="Search time, 95% within"
            value={formatPercentile(status.search_ms, 'p95', formatMilliseconds)}
            detail={`Half within ${formatPercentile(status.search_ms, 'p50', formatMilliseconds)}, last hour`}
          />
        </StatGrid>
      </section>
    </>
  );
}

export function SystemScreen() {
  const status = useOpsStatus();

  return (
    <PageBody
      action={
        <Button size="lg" disabled={status.isFetching} onClick={() => void status.refetch()}>
          {status.isFetching ? (
            <Spinner data-icon="inline-start" />
          ) : (
            <RefreshCwIcon aria-hidden="true" data-icon="inline-start" />
          )}
          Refresh
        </Button>
      }
    >
      <PageHeader
        title="System"
        description={
          status.dataUpdatedAt
            ? `Updated at ${new Date(status.dataUpdatedAt).toLocaleTimeString('en-IN')}. Refreshes every 10 s.`
            : 'The whole server.'
        }
      />
      {status.isPending ? <LoadingState label="Loading system status" /> : null}
      {status.isError ? (
        <ErrorState
          title="The server is not answering"
          error={status.error}
          onRetry={() => void status.refetch()}
        />
      ) : null}
      {status.data ? <Status status={status.data} /> : null}
    </PageBody>
  );
}
