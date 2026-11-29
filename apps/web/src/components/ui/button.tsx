import { Button as ButtonPrimitive } from '@base-ui/react/button';
import { cva, type VariantProps } from 'class-variance-authority';

import { cn } from '@/lib/utils';

const buttonVariants = cva(
  "group/button inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-control border-2 border-transparent bg-clip-padding text-body font-bold whitespace-nowrap transition-colors select-none disabled:pointer-events-none disabled:opacity-50 data-disabled:pointer-events-none data-disabled:opacity-50 aria-invalid:border-destructive [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-5",
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary-hover',
        outline:
          'border-primary bg-card text-primary hover:bg-accent hover:text-accent-foreground aria-expanded:bg-accent aria-expanded:text-accent-foreground',
        secondary:
          'bg-secondary text-secondary-foreground hover:bg-secondary-hover aria-expanded:bg-secondary-hover',
        ghost: 'text-foreground hover:bg-muted aria-expanded:bg-muted',
        destructive:
          'bg-destructive text-destructive-foreground hover:bg-destructive-hover',
        link: 'text-primary underline underline-offset-4 hover:text-primary-hover',
        // The one action on the landing, whose ground a theme may colour.
        cta: 'bg-cta text-cta-foreground hover:bg-cta-hover',
        'hero-link': 'text-hero-foreground underline underline-offset-4',
        // Only on the camera and viewer, which are dark in both themes.
        stage: 'bg-stage-foreground text-stage hover:bg-stage-muted-foreground',
        'stage-outline':
          'border-stage-muted-foreground bg-stage text-stage-foreground hover:border-stage-foreground',
      },
      size: {
        // `lg` is the one primary action of a guest screen, usually full width at the bottom.
        lg: 'h-control-lg px-6 text-lg',
        default: 'h-control px-5 has-data-[icon=inline-end]:pr-4 has-data-[icon=inline-start]:pl-4',
        sm: "h-control-sm px-3 has-data-[icon=inline-end]:pr-2.5 has-data-[icon=inline-start]:pl-2.5 [&_svg:not([class*='size-'])]:size-4",
        icon: 'size-control',
        'icon-sm': 'size-control-sm',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
);

function Button({
  className,
  variant = 'default',
  size = 'default',
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}

export { Button, buttonVariants };
