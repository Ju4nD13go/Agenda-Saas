import { useQuery } from '@tanstack/react-query'

import { businessesMeRetrieve } from '@/api/generated/businesses/businesses'

import { useMe } from './useMe'

// The business of whoever is logged in: its name, logo and slug (for the booking link).
// The owner and the professionals can read it; an account with no business yet asks nothing.
// Whoever changes the business (Ajustes) must invalidate ['business'], or the menu shows the old name.
export function useBusiness() {
  const { data: me } = useMe()
  return useQuery({
    queryKey: ['business'],
    queryFn: () => businessesMeRetrieve(),
    enabled: Boolean(me?.role),
    staleTime: 5 * 60 * 1000,
  })
}
