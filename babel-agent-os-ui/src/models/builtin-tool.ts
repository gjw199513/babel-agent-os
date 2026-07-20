import { type BaseResponse } from '@/models/base'

// 获取内置工具分类接口响应接口
export type GetCategoriesResponse = BaseResponse<
  Array<{
    category: string
    icon: string
    name: string
  }>
>

// 获取所有内置工具列表
export type GetBuiltinToolsResponse = BaseResponse<
  Array<{
    background: string
    category: string
    created_at: number
    description: string
    label: string
    name: string
    source_kind?: string
    source_repo?: string
    tools: Array<{
      name: string
      label: string
      description: string
      package_id?: string
      package_label?: string
      package_description?: string
      package_purpose?: string
      package_service_surface?: string
      source_repo?: string
      source_commit?: string
      source_note_id?: string
      workflow_role?: string
      [key: string]: any
    }>
  }>
>

// 获取指定内置工具详情
export type GetBuiltinToolResponse = BaseResponse<{
  name: string
  label: string
  description: string
  provider: {
    name: string
    label: string
    category: string
    background: string
    description: string
  }
  params: {
    name: string
    label: string
    type: string
    required: boolean
    default: any
    min: number
    max: number
    options: { value: string; label: string }[]
  }[]
  inputs: {
    type: string
    name: string
    required: boolean
    description: string
  }[]
  created_at: number
  package_id?: string
  package_label?: string
  package_description?: string
  package_purpose?: string
  package_service_surface?: string
}>
