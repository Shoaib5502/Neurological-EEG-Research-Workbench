import { describe, expect, it } from 'vitest'
import { AxiosError } from 'axios'
import { errorMessage } from '../src/api'

describe('API errors', () => {
  it('does not leak unknown error details', () => expect(errorMessage(new Error('sensitive'))).toBe('Something went wrong. Please try again.'))
  it('describes connection failures', () => expect(errorMessage(new AxiosError('offline'))).toMatch(/could not be reached/))
  it('describes timeouts', () => expect(errorMessage(new AxiosError('timeout', 'ECONNABORTED'))).toMatch(/timed out/))
})
