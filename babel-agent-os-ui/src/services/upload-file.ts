import { upload } from '@/utils/request'
import * as request from '@/utils/request'
import { type UploadFileResponse, type UploadImageResponse } from '@/models/upload-file'

// 上传图片服务
export const uploadImage = (image: File) => {
  // 1.构建表单并添加图片数据
  const formData = new FormData()
  formData.append('file', image)

  // 2.调用upload服务实现图片上传
  return upload<UploadImageResponse>(`/upload-files/image`, {
    data: formData,
  })
}

// 上传文件服务
export const uploadFile = (file: File) => {
  // 1.构建表单并添加图片数据
  const formData = new FormData()
  formData.append('file', file)

  // 2.调用upload服务实现图片上传
  return upload<UploadFileResponse>(`/upload-files/file`, {
    data: formData,
  })
}

/**
 * 检测图片是否包含文字
 * @param imageUrl 图片URL或图片key
 * @returns 包含检测结果的Promise
 */
export function checkImageText(imageUrl: string) {
  return request.get('/upload-files/check-image-text', {
    params: {
      image_key: imageUrl,
    },
  })
}

/**
 * 使用OCR识别图片文字内容
 * @param imageUrl 图片URL或图片key
 * @returns 包含识别结果的Promise
 */
export function recognizeImageText(imageUrl: string) {
  return request.get('/upload-files/recognize-image-text', {
    params: {
      image_key: imageUrl,
    },
  })
}

/**
 * 从文档中提取文字内容
 * @param fileUrl 文件URL或文件key
 * @returns 包含提取文字的Promise
 */
export function extractDocumentText(fileUrl: string) {
  return request.get('/upload-files/extract-document-text', {
    params: {
      file_key: fileUrl,
    },
  })
}

// HTML转图片功能已移至前端使用modern-screenshot实现
