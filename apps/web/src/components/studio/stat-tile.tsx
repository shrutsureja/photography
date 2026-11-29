import type { ReactNode } from 'react';

import { Card, CardContent } from '@/components/ui/card';

/** One number with what it means. `detail` carries the numerator and denominator of a rate. */
export function StatTile({
  label,
  value,
  detail,
  children,
}: {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <Card className="min-w-0">
      <CardContent className="flex flex-col gap-1">
        <dt className="text-sm text-muted-foreground">{label}</dt>
        <dd className="flex flex-col gap-1">
          <span className="text-2xl font-extrabold break-words">{value}</span>
          {detail ? <span className="text-sm text-muted-foreground">{detail}</span> : null}
          {children}
        </dd>
      </CardContent>
    </Card>
  );
}

export function StatGrid({ children }: { children: ReactNode }) {
  return <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">{children}</dl>;
}
