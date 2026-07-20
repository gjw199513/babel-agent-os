// 基础响应数据格式
export type BaseResponse<T> = {
  code: string
  message: string
  data: T
}

// 所有继承后端 PaginatorReq 的列表接口都遵循这个上限。
export const PAGINATION_MAX_PAGE_SIZE = 50
export const PAGINATION_DEFAULT_PAGE_SIZE = 20

export const normalizePageSize = (
  value: unknown,
  fallback = PAGINATION_DEFAULT_PAGE_SIZE,
): number => {
  const parsed = Number(value)
  if (!Number.isFinite(parsed)) return fallback
  return Math.min(Math.max(Math.trunc(parsed), 1), PAGINATION_MAX_PAGE_SIZE)
}

export const normalizePaginatorParams = <T extends Record<string, any>>(params: T): T => {
  if (!Object.prototype.hasOwnProperty.call(params, 'page_size') || params.page_size == null) {
    return params
  }
  return { ...params, page_size: normalizePageSize(params.page_size) } as T
}

// 基础分页数据结构
export type BasePaginatorRequest = { current_page: number; page_size: number }

// 基础分页响应数据格式
export type BasePaginatorResponse<T> = BaseResponse<{
  list: Array<T>
  paginator: {
    total_page: number
    total_record: number
    current_page: number
    page_size: number
  }
}>
