import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { Slot } from 'radix-ui'

import { cn } from '@/lib/utils'

// docs/design/DESIGN.md §3: 12 px corners, 15 px semibold text, nothing under 40 px high
const buttonVariants = cva(
  "group/button inline-flex shrink-0 items-center justify-center rounded-lg border border-transparent bg-clip-padding text-[0.9375rem] font-semibold whitespace-nowrap transition-colors duration-150 outline-none select-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background active:not-aria-[haspopup]:translate-y-px disabled:pointer-events-none disabled:opacity-50 aria-disabled:opacity-50 aria-invalid:border-error [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-[18px]",
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary-hover',
        outline:
          'border-border-strong bg-card text-foreground hover:bg-muted aria-expanded:bg-muted',
        // On sand, so it shows on a white card too
        secondary: 'bg-muted text-foreground hover:bg-border aria-expanded:bg-border',
        ghost:
          'text-primary hover:bg-accent hover:text-accent-foreground aria-expanded:bg-accent aria-expanded:text-accent-foreground',
        destructive:
          'bg-status-cancelled-bg text-status-cancelled-fg hover:border-status-cancelled focus-visible:ring-destructive',
        // Only for "Ir a mi agenda"
        dark: 'bg-foreground text-background hover:bg-foreground/90',
        link: 'text-primary underline-offset-4 hover:text-primary-hover hover:underline',
      },
      size: {
        sm: 'h-10 gap-1.5 px-3.5 text-sm',
        default: 'h-11 gap-2 px-5',
        lg: 'h-12 gap-2 px-[22px]',
        // The fixed button at the bottom of the phone screen
        xl: 'h-[52px] gap-2 rounded-[14px] px-6 text-base',
        'icon-sm': 'size-10',
        icon: 'size-11',
        'icon-lg': 'size-12',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)

type ButtonProps = React.ComponentProps<'button'> &
  VariantProps<typeof buttonVariants> & {
    /** Give the look to the only child (a <Link>, an <a>) instead of drawing a <button> */
    asChild?: boolean
  }

function Button({ className, variant = 'default', size = 'default', asChild = false, ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : 'button'

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

// eslint-disable-next-line react-refresh/only-export-components -- shadcn shares the classes with links
export { Button, buttonVariants }
