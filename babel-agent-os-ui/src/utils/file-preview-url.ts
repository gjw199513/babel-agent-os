const LEGACY_W3C_DUMMY_PDF_URL =
  'https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf'

export const CORS_ENABLED_SAMPLE_PDF_URL =
  'https://mozilla.github.io/pdf.js/web/compressed.tracemonkey-pldi-09.pdf'

/**
 * Old structured-service test workflows persisted W3C's sample PDF URL.
 * That endpoint does not permit browser fetches from the workbench origin,
 * while PDF.js must fetch the file to render it.
 */
export const normalizePreviewUrl = (url: string) =>
  url === LEGACY_W3C_DUMMY_PDF_URL ? CORS_ENABLED_SAMPLE_PDF_URL : url

export const isExternalPreviewUrl = (url: string) => {
  if (!/^https?:\/\//i.test(url)) return false

  try {
    const parsed = new URL(url)
    return parsed.hostname !== window.location.hostname
  } catch {
    return false
  }
}

export const previewRequestUrl = (url: string, apiPrefix: string) => {
  if (!/^https?:\/\//i.test(url)) return url

  try {
    const parsed = new URL(url)
    if (parsed.hostname !== window.location.hostname) {
      return `${apiPrefix}/upload-files/preview?url=${encodeURIComponent(url)}`
    }
    return parsed.origin === window.location.origin
      ? url
      : `${apiPrefix}${parsed.pathname}${parsed.search}`
  } catch {
    return url
  }
}
