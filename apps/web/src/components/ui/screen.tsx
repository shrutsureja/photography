import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** One phone-shaped column: a body that grows and the actions pinned in thumb reach. */
function Screen({ className, ...props }: ComponentProps<'main'>) {
  return (
    <main
      data-slot="screen"
      className={cn('mx-auto flex min-h-dvh w-full max-w-md flex-col', className)}
      {...props}
    />
  );
}

function ScreenBody({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      data-slot="screen-body"
      className={cn('flex flex-1 flex-col gap-stack px-gutter py-4', className)}
      {...props}
    />
  );
}

function ScreenActions({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      data-slot="screen-actions"
      className={cn(
        'sticky bottom-0 z-10 flex flex-col gap-2 bg-background px-gutter pt-3 pb-[max(var(--page-gutter),env(safe-area-inset-bottom))]',
        className,
      )}
      {...props}
    />
  );
}

/** "Step 2 of 3" with a bar for each step. */
function Steps({ step, total }: { step: number; total: number }) {
  return (
    <div data-slot="steps" className="flex flex-1 flex-col items-end gap-2">
      <p className="text-muted-foreground">
        Step {step} of {total}
      </p>
      <div aria-hidden="true" className="flex w-full gap-1.5">
        {Array.from({ length: total }, (_, index) => (
          <span
            key={index}
            className={cn('h-1.5 flex-1 rounded-full', index < step ? 'bg-primary' : 'bg-muted')}
          />
        ))}
      </div>
    </div>
  );
}

export { Screen, ScreenActions, ScreenBody, Steps };
