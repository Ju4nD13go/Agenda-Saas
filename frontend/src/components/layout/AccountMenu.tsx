import { ChevronDown, LogOut, QrCode } from 'lucide-react'
import { useRef } from 'react'
import toast from 'react-hot-toast'
import { useNavigate } from 'react-router-dom'

import type { Business, Me } from '@/api/generated/model'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import { logOut } from '@/services/session'

import { initials, ROLE_NAMES } from './sections'

type AccountMenuProps = {
  me: Me
  business?: Business
  // 'sidebar': the business card at the top of the sidebar. 'top': your initials, top right on the phone.
  variant: 'sidebar' | 'top'
  // On the phone the QR lives here: the sidebar, with its card, is not there.
  // It gets this menu's button, to give it the focus back when the QR closes.
  onShowQr?: (trigger: HTMLElement | null) => void
}

const ITEM = 'min-h-11 gap-2.5 rounded-lg px-2.5 text-[0.9375rem] [&_svg:not([class*=size-])]:size-[18px]'

// Whose account this is, and "Cerrar sesión". The owner and the professionals have it.
export default function AccountMenu({ me, business, variant, onShowQr }: AccountMenuProps) {
  const navigate = useNavigate()
  const trigger = useRef<HTMLButtonElement>(null)
  const showQr = useRef(false)
  const name = me.full_name || me.email

  const handleLogout = async () => {
    try {
      await logOut()
      navigate('/login')
    } catch {
      toast.error('No pudimos cerrar tu sesión. Revisa tu internet e inténtalo de nuevo.')
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        {variant === 'sidebar' ? (
          <button
            ref={trigger}
            type="button"
            className="flex w-full items-center gap-2.5 rounded-xl border border-sidebar-border p-2.5 text-left transition-colors outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background data-[state=open]:bg-muted"
          >
            <span className="sr-only">Tu cuenta: </span>
            {business || me.business_name ? (
              <>
                <Avatar text={initials(business?.name ?? me.business_name ?? '')} image={business?.logo_url} />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate text-sm font-semibold text-foreground">
                    {business?.name ?? me.business_name}
                  </span>
                  <span className="text-xs text-muted-foreground">{ROLE_NAMES[me.role ?? ''] ?? ''}</span>
                </span>
              </>
            ) : (
              <>
                <Avatar text={initials(name)} round />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate text-sm font-semibold text-foreground">{name}</span>
                </span>
              </>
            )}
            {/* The usual sign of "this opens a menu" */}
            <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
          </button>
        ) : (
          <button
            ref={trigger}
            type="button"
            className="flex size-11 shrink-0 items-center justify-center rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            <span className="sr-only">Tu cuenta</span>
            <Avatar text={initials(name)} round className="size-10 text-[13px]" />
          </button>
        )}
      </DropdownMenuTrigger>

      <DropdownMenuContent
        align={variant === 'top' ? 'end' : 'start'}
        className={cn('max-w-[calc(100vw-2rem)] p-1.5', variant === 'top' ? 'w-72' : 'w-64')}
        onCloseAutoFocus={(event: Event) => {
          // The QR opens once the menu is closed: opening both at once would fight over the focus
          if (!showQr.current) return
          showQr.current = false
          event.preventDefault()
          onShowQr?.(trigger.current)
        }}
      >
        <DropdownMenuLabel className="flex flex-col gap-0.5 px-2.5 py-2 text-[0.9375rem] font-normal">
          <span className="text-xs font-semibold text-muted-foreground">Tu cuenta</span>
          <span className="font-semibold text-foreground">{name}</span>
          {me.full_name && <span className="text-[13px] break-all text-muted-foreground">{me.email}</span>}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {onShowQr && (
          <DropdownMenuItem className={ITEM} onSelect={() => (showQr.current = true)}>
            <QrCode aria-hidden="true" />
            Ver el QR de tu página
          </DropdownMenuItem>
        )}
        {/* Signing out stands apart, so nobody taps it by mistake and everyone finds it */}
        {onShowQr && <DropdownMenuSeparator />}
        <DropdownMenuItem className={ITEM} onSelect={handleLogout}>
          <LogOut aria-hidden="true" />
          Cerrar sesión
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

// A business's logo or initials (rounded square), or a person's initials (circle)
function Avatar({ text, image, round, className }: { text: string; image?: string; round?: boolean; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        'flex size-8 shrink-0 items-center justify-center overflow-hidden bg-brand text-xs font-bold text-brand-foreground',
        round ? 'rounded-full' : 'rounded-[9px]',
        className,
      )}
    >
      {image ? <img src={image} alt="" className="size-full object-cover" /> : text}
    </span>
  )
}
