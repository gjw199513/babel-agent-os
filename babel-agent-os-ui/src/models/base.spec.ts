import { describe, expect, it } from 'vitest'
import { PAGINATION_MAX_PAGE_SIZE, normalizePageSize, normalizePaginatorParams } from './base'

describe('pagination request contract', () => {
  it('clamps page sizes to the backend 1-50 range', () => {
    expect(normalizePageSize(100)).toBe(PAGINATION_MAX_PAGE_SIZE)
    expect(normalizePageSize(0)).toBe(1)
    expect(normalizePageSize('not-a-number')).toBe(20)
  })

  it('does not mutate unrelated query parameters', () => {
    const params = { current_page: 1, page_size: PAGINATION_MAX_PAGE_SIZE + 50, status: 'draft' }
    expect(normalizePaginatorParams(params)).toEqual({
      current_page: 1,
      page_size: 50,
      status: 'draft',
    })
    expect(params.page_size).toBe(PAGINATION_MAX_PAGE_SIZE + 50)
  })
})
