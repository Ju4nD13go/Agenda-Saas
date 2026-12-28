import * as React from 'react'
import { Switch as SwitchPrimitive } from 'radix-ui'

import { cn } from '@/lib/utils'

// It must say what it turns on ("Visible en tu página: Corte clásico"): TypeScript asks for it
type Named = { 'aria-label': string } | { 'aria-labelledby': string }

/**
 * On and off, like "Visible en tu página". 44×24 px; the invisible edge (after:) makes the
 * area you can tap 40 px high, so leave 8 px free above and below it. Next to it, say the
 * state in words too ("Visible" / "Oculto"), not only with the color.
 */
function Switch({ className, ...props }: React.ComponentProps<typeof SwitchPrimitive.Root> & Named) {
  return (
    <SwitchPrimitive.Root
      data-slot="switch"
      className={cn(
        'peer relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full p-0.5 transition-colors duration-150 outline-none',
        "after:absolute after:-inset-x-1 after:-inset-y-2 after:content-['']",
        'focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
        'data-[state=checked]:bg-primary data-[state=unchecked]:bg-input',
        'disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    >
      <SwitchPrimitive.Thumb
        data-slot="switch-thumb"
        className="pointer-events-none block size-5 rounded-full bg-switch-thumb transition-transform duration-150 data-[state=checked]:translate-x-5 data-[state=unchecked]:translate-x-0"
      />
    </SwitchPrimitive.Root>
  )
}

export { Switch }
