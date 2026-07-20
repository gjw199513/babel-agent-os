import type { RouteLocationRaw, Router } from 'vue-router'

export const openRouteInNewTab = (router: Router, location: RouteLocationRaw) => {
  const { href } = router.resolve(location)
  return window.open(href, '_blank', 'noopener,noreferrer')
}
