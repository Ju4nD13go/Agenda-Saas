import { QueryClient } from '@tanstack/react-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Retry only connection or server problems: a 4xx answer will not change by asking again
      retry: (failures, error) => !(error.response?.status < 500) && failures < 3,
    },
  },
})
