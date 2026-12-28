import { useQuery } from '@tanstack/react-query'

import { usersMeRetrieve } from '../api/generated/users/users'

// Who is logged in and their role: 'owner' sees the whole business, 'staff' only their agenda.
// The answer's type (Me) comes from the backend's openapi.yaml.
export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => usersMeRetrieve(),
    staleTime: 5 * 60 * 1000,
  })
}
