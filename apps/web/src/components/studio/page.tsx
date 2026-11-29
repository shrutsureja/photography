import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

export function PageHeader({
  title,
  description,
  aside,
}: {
  title: string;
  description?: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-extrabold break-words">{title}</h1>
        {description ? <p className="text-muted-foreground">{description}</p> : null}
      </div>
      {aside ? <div className="flex flex-wrap items-center gap-2">{aside}</div> : null}
    </header>
  );
}

/**
 * The content of a studio screen. `action` is the one primary action: in thumb reach at the bottom
 * of a phone, bottom right on a wide screen.
 */
export function PageBody({
  children,
  action,
  className,
}: {
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <>
      <main className={cn('flex flex-1 flex-col gap-section p-gutter', className)}>{children}</main>
      {action ? (
        <div className="sticky bottom-0 z-10 flex flex-col border-t bg-card p-gutter pb-[max(var(--page-gutter),env(safe-area-inset-bottom))] md:flex-row md:justify-end">
          {action}
        </div>
      ) : null}
    </>
  );
}

export function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className="text-lg font-bold">{children}</h2>;
}
