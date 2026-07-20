import { describe, expect, it } from 'vitest'

import {
  CORS_ENABLED_SAMPLE_PDF_URL,
  isExternalPreviewUrl,
  normalizePreviewUrl,
  previewRequestUrl,
} from './file-preview-url'

describe('file preview URL normalization', () => {
  it('replaces the legacy W3C PDF sample that blocks CORS', () => {
    expect(
      normalizePreviewUrl('https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf'),
    ).toBe(CORS_ENABLED_SAMPLE_PDF_URL)
  })

  it('preserves real file URLs unchanged', () => {
    expect(normalizePreviewUrl('/api/upload-files/local/example.pdf')).toBe(
      '/api/upload-files/local/example.pdf',
    )
  })

  it('routes a different host through the preview proxy', () => {
    expect(isExternalPreviewUrl('https://example.com/file.pdf')).toBe(true)
    expect(isExternalPreviewUrl('/api/upload-files/local/example.pdf')).toBe(false)
    expect(previewRequestUrl('https://example.com/file.pdf', '/api')).toBe(
      '/api/upload-files/preview?url=https%3A%2F%2Fexample.com%2Ffile.pdf',
    )
  })
})
