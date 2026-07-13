<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { type Form, Message, type ValidatedError } from '@arco-design/web-vue'
import { useGetStructuredService, useCreateStructuredService, useUpdateStructuredService } from '@/hooks/use-structured-service'
import { useWorkflow } from '@/hooks/use-workflow'
import { useUploadImage } from '@/hooks/use-upload-file'
import { getWorkflow } from '@/services/workflow'

// 1.定义自定义组件所需数据
const props = defineProps({
  structured_service_id: { type: String, default: '', required: false },
  visible: { type: Boolean, required: true },
  callback: { type: Function, required: false },
})
const emits = defineEmits(['update:visible', 'update:structured_service_id'])
const { assistant, loading, fetchStructuredService } = useGetStructuredService()
const { loading: createLoading, handleCreateStructuredService } = useCreateStructuredService()
const { loading: updateLoading, handleUpdateStructuredService } = useUpdateStructuredService()
const { workflows, fetchWorkflows } = useWorkflow()
const { image_url, handleUploadImage } = useUploadImage()
const workflowLoading = ref(false)

// 是否为开发环境 - 用于显示调试信息
const isDevelopment = computed(() => import.meta.env.MODE === 'development')

const defaultConfig = {
  form: {
    template: 'standard',
    theme: 'blue',
    layout: 'single',
    fields: [],
  },
  output: {
    type: 'html',
    display_mode: 'inline',
    syntax_highlight: true,
  },
  settings: {
    require_login: false,
    collect_statistics: true,
    max_execution_time: 300,
  },
}

const defaultForm = {
  fileList: [] as any,
  icon: '',
  name: '',
  description: '',
  workflow_id: '',
  config: { ...defaultConfig },
}

const form = ref({ ...defaultForm })
const formRef = ref<InstanceType<typeof Form>>()

// 导入相关状态
const showImportSection = ref(false)
const importFileList = ref<any[]>([])
const importUploading = ref(false)

// 2.定义隐藏模态窗函数
const hideModal = () => emits('update:visible', false)

// 切换导入区域显示
const toggleImportSection = () => {
  showImportSection.value = !showImportSection.value
}

const getImportFile = () => {
  const fileItem = importFileList.value[0]
  return fileItem?.file || fileItem?.originFile || fileItem?.raw || null
}

const handleImportStructuredService = async () => {
  if (importFileList.value.length === 0) {
    Message.error('请选择要上传的YAML文件')
    return
  }

  const file = getImportFile()
  if (!file) {
    Message.error('未读取到文件内容，请重新选择YAML文件')
    return
  }

  const fileName = String(file.name || '')
  if (!fileName.endsWith('.yaml') && !fileName.endsWith('.yml')) {
    Message.error('请上传YAML格式的文件(.yaml或.yml)')
    return
  }

  try {
    importUploading.value = true
    const content = await file.text()
    const looksLikeWorkflow =
      content.includes('tool_call_name:') &&
      content.includes('nodes:') &&
      content.includes('edges:')

    if (looksLikeWorkflow) {
      Message.error('这是工作流YAML，不是结构化服务配置。请到“工作流”列表点击“创建工作流 -> 导入工作流”。')
      return
    }

    Message.error('结构化服务YAML导入接口尚未接入。当前请先手动创建结构化服务，并选择已发布工作流。')
  } catch (error) {
    Message.error('读取YAML文件失败，请重新选择文件')
  } finally {
    importUploading.value = false
  }
}

// 3.定义表单提交函数
const saveStructuredService = async ({
  errors,
}: {
  errors: Record<string, ValidatedError> | undefined
}) => {
  // 3.1 判断表单是否出错
  if (errors) return

  // 3.2 检测是保存还是新增，调用不同的API接口
  try {
    if (!form.value.name) {
      Message.error('请输入结构化服务名称')
      return
    }

    if (!form.value.workflow_id) {
      Message.error('请选择关联工作流')
      return
    }

    // 构建提交数据
    const submitData = {
      name: form.value.name,
      description: form.value.description,
      workflow_id: form.value.workflow_id,
      icon: form.value.icon,
      config: form.value.config,
    }

    if (props.structured_service_id) {
      await handleUpdateStructuredService(props.structured_service_id, submitData)
      // 更新成功消息已在hook中处理
    } else {
      const result = await handleCreateStructuredService(submitData)
      // 创建成功消息已在hook中处理
      // 不再直接跳转到详情页，避免路由错误
    }

    // 3.3 完成保存操作，隐藏模态窗并调用回调函数
    emits('update:visible', false)
    props.callback && props.callback()
  } catch (error) {
    Message.error('保存失败')
  }
}

// 当选择工作流时，获取工作流详情并填充描述
const handleWorkflowChange = async (workflowId: string) => {
  if (!workflowId) return

  try {
    workflowLoading.value = true
    const resp = await getWorkflow(workflowId)
    if (resp.data && resp.data.description) {
      // 只有当用户未手动修改描述或描述为空时才自动填充
      if (!form.value.description || form.value.description === '') {
        form.value.description = resp.data.description
      }
    }
  } catch (error) {
    // 错误处理
  } finally {
    workflowLoading.value = false
  }
}

// 4.监听模态窗显示状态变化
watch(
  () => props.visible,
  async (newValue) => {
    // 4.1 清除表单校验信息
    formRef.value?.resetFields()

    // 4.2 判断弹窗是打开还是关闭
    if (newValue) {
      // 加载工作流列表
      await fetchWorkflows({ status: 'published' })

      // 4.3 开启弹窗，需要检测下是更新还是创建操作
      if (props.structured_service_id) {
        // 4.4 调用接口获取结构化服务详情
        const assistantData = await fetchStructuredService(props.structured_service_id)

        // 4.5 更新表单数据
        if (assistantData) {
          form.value = {
            fileList: assistantData.icon
              ? [{ uid: '1', name: '结构化服务图标', url: assistantData.icon }]
              : [],
            icon: assistantData.icon || '',
            name: assistantData.name,
            description: assistantData.description || '',
            workflow_id: assistantData.workflow_id,
            config: assistantData.config || { ...defaultConfig },
          }
        } else {
          // 处理结构化服务详情为空的情况
        }
      } else {
        // 重置表单数据为默认值
        form.value = { ...defaultForm }
      }
    } else {
      // 4.6 关闭弹窗，需要清空表单数据
      form.value = { ...defaultForm }
      formRef.value?.resetFields()
      emits('update:structured_service_id', '')
      // 重置导入相关状态
      showImportSection.value = false
    }
  },
)

// 监听工作流ID变化
watch(
  () => form.value.workflow_id,
  (newWorkflowId) => {
    if (newWorkflowId) {
      handleWorkflowChange(newWorkflowId)
    }
  },
)
</script>

<template>
  <a-modal :width="520" :visible="props.visible" hide-title :footer="false" modal-class="rounded-xl"
    @cancel="hideModal">
    <!-- 顶部标题 -->
    <div class="flex items-center justify-between">
      <div class="text-lg font-bold text-gray-700">
        {{ props.structured_service_id === '' ? '创建结构化服务' : '编辑结构化服务' }}
      </div>
      <a-button type="text" class="!text-gray-700" size="small" @click="hideModal">
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>

    <!-- 导入结构化服务区域 -->
    <div v-if="showImportSection" class="pt-6 pb-4">
      <div class="mb-4">
        <div class="flex justify-between items-center mb-3">
          <div class="text-base font-semibold text-gray-700">导入结构化服务</div>
        </div>
        <p class="text-gray-600 mb-2">请选择YAML格式的结构化服务配置文件进行导入</p>
        <a-upload v-model:file-list="importFileList" :accept="'.yaml,.yml'" :multiple="false" :limit="1"
          :auto-upload="false" :show-file-list="true"
          :show-upload-button="true" list-type="text" class="w-full" drag>
          <template #upload-button>
            <div class="flex flex-col items-center">
              <div class="text-3xl mb-2 text-blue-600">
                <icon-upload />
              </div>
              <p class="mb-2">点击或拖拽文件到此区域上传</p>
              <p class="text-gray-400 text-xs">支持 .yaml 或 .yml 文件</p>
            </div>
          </template>
        </a-upload>
      </div>

      <div class="flex justify-end">
        <a-space :size="16">
          <a-button class="rounded-lg" html-type="button" @click="toggleImportSection">取消</a-button>
          <a-button
            :loading="importUploading"
            type="primary"
            class="rounded-lg"
            html-type="button"
            @click="handleImportStructuredService"
          >
            导入
          </a-button>
        </a-space>
      </div>

      <a-divider />
    </div>

    <!-- 中间表单 -->
    <div class="pt-6" v-if="!showImportSection">


      <a-form ref="formRef" :model="form" layout="vertical" @submit="saveStructuredService">
        <!-- 结构化服务图标上传 -->
        <a-form-item field="fileList" hide-label>
          <a-upload :limit="1" list-type="picture-card" accept="image/png, image/jpeg" class="!w-auto mx-auto"
            v-model:file-list="form.fileList" image-preview :custom-request="(option: any) => {
              // 1.从option中提取数据
              const { fileItem, onSuccess, onError } = option

              // 2.使用普通异步函数完成上传
              const uploadTask = async () => {
                try {
                  await handleUploadImage(fileItem.file as File)
                  form.icon = image_url
                  onSuccess(image_url)
                } catch (error) {
                  onError(error)
                }
              }
              uploadTask()

              return { abort: () => { } }
            }
              " :on-before-remove="async () => {
                form.icon = ''
                return true
              }
                " />
        </a-form-item>

        <a-form-item field="name" label="结构化服务名称" asterisk-position="end"
          :rules="[{ required: true, message: '结构化服务名称不能为空' }]">
          <a-input v-model="form.name" placeholder="请输入结构化服务名称" />
        </a-form-item>

        <a-form-item field="workflow_id" label="关联工作流" asterisk-position="end"
          :rules="[{ required: true, message: '请选择关联工作流' }]">
          <a-select v-model="form.workflow_id" placeholder="请选择工作流" :loading="workflowLoading">
            <a-option v-for="workflow in workflows" :key="workflow.id" :value="workflow.id">
              {{ workflow.name }}
            </a-option>
          </a-select>
        </a-form-item>

        <a-form-item field="description" label="结构化服务描述">
          <a-textarea v-model="form.description" placeholder="请输入结构化服务描述，也可选择工作流后自动填充"
            :auto-size="{ minRows: 4, maxRows: 8 }" :max-length="800" show-word-limit />
        </a-form-item>

        <!-- 底部按钮 -->
        <div class="flex items-center justify-between">
          <a-button type="outline" html-type="button" @click="toggleImportSection">
            <template #icon>
              <icon-import />
            </template>
            导入结构化服务
          </a-button>
          <a-space :size="16">
            <a-button class="rounded-lg" html-type="button" @click="hideModal">取消</a-button>
            <a-button :loading="loading" type="primary" html-type="submit" class="rounded-lg">
              保存
            </a-button>
          </a-space>
        </div>
      </a-form>
    </div>
  </a-modal>
</template>

<style scoped></style>
