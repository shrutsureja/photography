'use client';

import { RefreshCwIcon } from 'lucide-react';

import { PageBody, PageHeader, SectionTitle } from '@/components/studio/page';
import { ErrorState, LoadingState } from '@/components/studio/states';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { useCurrentEvent } from '@/features/studio-events/current-event';
import { Cost } from '@/features/studio-stats/cost';
import { Funnel } from '@/features/studio-stats/funnel';
import { Library } from '@/features/studio-stats/library';
import { Matching } from '@/features/studio-stats/matching';
import { useStats } from '@/features/studio-stats/queries';

export function StatsScreen() {
  const event = useCurrentEvent();
  const stats = useStats(event.id);

  return (
    <PageBody
      action={
        <Button size="lg" disabled={stats.isFetching} onClick={() => void stats.refetch()}>
          {stats.isFetching ? (
            <Spinner data-icon="inline-start" />
          ) : (
            <RefreshCwIcon aria-hidden="true" data-icon="inline-start" />
          )}
          Refresh
        </Button>
      }
    >
      <PageHeader title="Statistics" description={event.name} />
      {stats.isPending ? <LoadingState label="Loading statistics" /> : null}
      {stats.isError ? (
        <ErrorState error={stats.error} onRetry={() => void stats.refetch()} />
      ) : null}
      {stats.data ? (
        <>
          <section className="flex flex-col gap-stack">
            <SectionTitle>Guests</SectionTitle>
            {stats.data.funnel.opened === 0 && stats.data.funnel.entered === 0 ? (
              <p className="text-muted-foreground">Nobody has opened the link yet.</p>
            ) : null}
            <Card className="lg:max-w-xl">
              <CardContent>
                <Funnel funnel={stats.data.funnel} />
              </CardContent>
            </Card>
          </section>
          <section className="flex flex-col gap-stack">
            <SectionTitle>Matching</SectionTitle>
            <Matching matching={stats.data.matching} />
          </section>
          <section className="flex flex-col gap-stack">
            <SectionTitle>Library</SectionTitle>
            <Library library={stats.data.library} />
          </section>
          <section className="flex flex-col gap-stack">
            <SectionTitle>Cost inputs</SectionTitle>
            <Cost cost={stats.data.cost} />
          </section>
        </>
      ) : null}
    </PageBody>
  );
}
