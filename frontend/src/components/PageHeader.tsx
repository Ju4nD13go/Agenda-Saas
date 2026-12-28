import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

type PageHeaderProps = {
  title: string
  // One short sentence: what this page is for
  description?: ReactNode
  // The page's main buttons ("Nuevo servicio"…)
  actions?: ReactNode
  className?: string
}

// The top of every section of the panel: the same title size and place everywhere
export default function PageHeader({ title, description, actions, className }: PageHeaderProps) {
  return (
    <header className={cn('mb-5 flex flex-wrap items-end gap-3', className)}>
      <div className="mr-auto flex min-w-0 flex-col gap-1">
        <h1 className="font-heading text-[22px] leading-tight font-extrabold tracking-[-0.02em] md:text-[28px]">
          {title}
        </h1>
        {description && <p className="text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}
