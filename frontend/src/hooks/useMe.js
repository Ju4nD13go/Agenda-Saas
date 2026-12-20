import { useQuery } from '@tanstack/react-query'
import api from '../services/api'

// Who is logged in and their role: 'owner' sees the whole business, 'staff' only their agenda.
export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => (await api.get('/users/me/')).data,
    staleTime: 5 * 60 * 1000,
  })
}

export function useIsOwner() {
  const { data } = useMe()
  return data?.role === 'owner'
}
