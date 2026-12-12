import axios from 'axios'

// Same-origin by default. Authentication and response adapters must be added only
// once the backend's session and API contracts are agreed.
export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || '', timeout: 30000 })

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 401) return 'Your session is not authorized. Please sign in.'
    if (error.response?.status === 403) return 'You do not have permission to access this resource.'
    if (error.code === 'ECONNABORTED') return 'The request timed out. Please try again.'
    if (!error.response) return 'The service could not be reached. Check your connection and try again.'
    return `The service returned an error (${error.response.status}).`
  }
  return 'Something went wrong. Please try again.'
}
