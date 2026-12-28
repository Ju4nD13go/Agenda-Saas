import * as React from 'react'

import { cn } from '@/lib/utils'

/**
 * 44 px high, white, 12 px corners and an edge dark enough to see (--input, 3:1).
 * Text is 16 px on the phone (under 16 px the iPhone zooms in when you tap the field)
 * and 15 px from 768 px up, as in DESIGN.md.
 */
function Input({ className, type, ...props }: React.ComponentProps<'input'>) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        'h-11 w-full min-w-0 rounded-lg border border-input bg-card px-3.5 text-base text-foreground transition-colors duration-150 outline-none md:text-[0.9375rem]',
        'file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground',
        'placeholder:text-muted-foreground',
        'focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/30',
        'disabled:pointer-events-none disabled:cursor-not-allowed disabled:bg-muted disabled:opacity-60',
        'aria-invalid:border-error aria-invalid:ring-2 aria-invalid:ring-error/20',
        className,
      )}
      {...props}
    />
  )
}

export { Input }
