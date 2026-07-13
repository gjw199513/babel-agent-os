// 结构化服务相关类型定义

export interface StructuredService {
  id: string
  account_id: string
  name: string
  description?: string
  icon?: string
  workflow_id: string
  config: any
  draft_config: any
  status: string
  published_at?: string
  updated_at: string
  created_at: string
}

export interface StructuredServiceExecution {
  id: string
  structured_service_id: string
  account_id?: string
  user_ip?: string
  input_data: any
  output_data?: any
  status: string
  execution_time?: number
  updated_at: string
  created_at: string
}

export interface StructuredServiceListResp {
  code: string
  data: {
    list: StructuredService[]
    paginator: {
      current_page: number
      page_size: number
      total_page: number
      total_record: number
    }
  }
  message: string
}

export interface StructuredServiceExecutionListResp {
  code: string
  data: {
    list: StructuredServiceExecution[]
    paginator: {
      current_page: number
      page_size: number
      total_page: number
      total_record: number
    }
  }
  message: string
}

export interface StructuredServiceDetailResp {
  code: string
  data: StructuredService
  message: string
}