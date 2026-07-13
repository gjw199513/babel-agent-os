/**
 * 白名单配置
 * 白名单内的请求不进行 code 的判断，直接返回响应结果
 * 可以是完整的URL路径，也可以是URL的一部分
 */
const runtimeProfileKey = 'babel-agent-os.runtimeProfile'

const getRuntimeProfile = () => {
  return localStorage.getItem(runtimeProfileKey) || import.meta.env.VITE_RUNTIME_PROFILE || 'local'
}

export const getWhitelistUrls = (): string[] => {
  const urls = ['/runtime/bootstrap-status']
  if (getRuntimeProfile() === 'local') return urls
  return [...urls, '/auth/register']
}

/**
 * 检查URL是否在白名单中
 * @param url 请求的URL
 * @returns 是否在白名单中
 */
export const isInWhitelist = (url: string): boolean => {
  return getWhitelistUrls().some((whiteUrl) => url.includes(whiteUrl))
}
