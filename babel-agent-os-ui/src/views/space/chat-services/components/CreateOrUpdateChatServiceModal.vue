<script setup lang="ts">
import { ref, watch } from 'vue'
import { type Form, Message, type ValidatedError } from '@arco-design/web-vue'
import { useCreateChatService, useGetChatService, useUpdateChatService } from '@/hooks/use-chat-service'
import { useUploadImage } from '@/hooks/use-upload-file'
import { useRouter } from 'vue-router'
import { importChatServiceYaml } from '@/services/chat-service'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, default: '', required: false },
  visible: { type: Boolean, required: true },
  callback: { type: Function, required: false },
})
const emits = defineEmits(['update:visible', 'update:chat_service_id'])
const { loading: createChatServiceLoading, handleCreateChatService } = useCreateChatService()
const { loading: updateChatServiceLoading, handleUpdateChatService } = useUpdateChatService()
const { app, loadChatService } = useGetChatService()
const { image_url, handleUploadImage } = useUploadImage()
const defaultForm = {
  fileList: [] as any,
  icon: '',
  name: '',
  description: '',
}
const form = ref({ ...defaultForm })
const formRef = ref<InstanceType<typeof Form>>()
const router = useRouter()

// 导入相关状态
const showImportSection = ref(false)
const importFileList = ref<any[]>([])
const importUploading = ref(false)

// 2.定义隐藏模态窗函数
const hideModal = () => emits('update:visible', false)

// 3.定义表单提交函数
const saveChatService = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 3.1 判断表单是否出错
  if (errors) return

  // 3.2 检测是保存还是新增，调用不同的API接口
  if (props.chat_service_id) {
    await handleUpdateChatService(props.chat_service_id, form.value)
  } else {
    await handleCreateChatService(form.value)
  }

  // 3.3 完成保存操作，隐藏模态窗并调用回调函数
  emits('update:visible', false)
  props.callback && props.callback()
}

// 切换导入区域显示
const toggleImportSection = () => {
  showImportSection.value = !showImportSection.value
}

// 处理对话式服务导入
const handleImportChatService = async () => {
  if (importFileList.value.length === 0) {
    Message.error('请选择要上传的YAML文件')
    return
  }

  const file = importFileList.value[0].file

  // 检查文件类型
  if (!file.name.endsWith('.yaml') && !file.name.endsWith('.yml')) {
    Message.error('请上传YAML格式的文件(.yaml或.yml)')
    return
  }

  try {
    importUploading.value = true
    const result = await importChatServiceYaml(file)
    Message.success('导入对话式服务成功')

    // 关闭模态框
    emits('update:visible', false)

    // 调用回调函数刷新列表
    props.callback && props.callback()

    // 如果有ID，跳转到详情页
    if (result.data && result.data.id) {
      router.push({
        name: 'space-chat-services-detail',
        params: { chat_service_id: result.data.id },
      })
    }
  } catch (error: any) {
    Message.error(`导入失败: ${error.message}`)
  } finally {
    importUploading.value = false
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
      // 4.3 开启弹窗，需要检测下是更新还是创建操作
      if (props.chat_service_id) {
        // 4.4 调用接口获取文档片段详情
        await loadChatService(props.chat_service_id)

        // 4.5 更新表单数据
        form.value = {
          fileList: [{ uid: '1', name: '对话式服务图标', url: app.value.icon }],
          icon: app.value.icon,
          name: app.value.name,
          description: app.value.description,
        }
      }
    } else {
      // 4.6 关闭弹窗，需要清空表单数据
      form.value = defaultForm
      formRef.value?.resetFields()
      emits('update:chat_service_id', '')
      // 重置导入相关状态
      showImportSection.value = false
      importFileList.value = []
    }
  },
)
</script>

<template>
  <a-modal
    :width="520"
    :visible="props.visible"
    hide-title
    :footer="false"
    modal-class="rounded-xl"
    @cancel="hideModal"
  >
    <!-- 顶部标题 -->
    <div class="flex items-center justify-between">
      <div class="text-lg font-bold text-gray-700">
        {{ props.chat_service_id === '' ? '创建 对话式服务' : '编辑 对话式服务' }}
      </div>
      <a-button type="text" class="!text-gray-700" size="small" @click="hideModal">
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>

    <!-- 导入对话式服务区域 -->
    <div v-if="showImportSection" class="pt-6 pb-4">
      <div class="mb-4">
        <div class="flex justify-between items-center mb-3">
          <div class="text-base font-semibold text-gray-700">导入对话式服务</div>
        </div>
        <p class="text-gray-600 mb-2">请选择YAML格式的对话式服务配置文件进行导入</p>
        <a-upload
          :accept="'.yaml,.yml'"
          :multiple="false"
          :file-list="importFileList"
          :limit="1"
          @change="(list: any) => (importFileList = list)"
          :auto-upload="false"
          :show-file-list="true"
          :show-upload-button="true"
          list-type="text"
          class="w-full"
          drag
        >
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
          <a-button class="rounded-lg" @click="toggleImportSection">取消</a-button>
          <a-button
            :loading="importUploading"
            type="primary"
            class="rounded-lg"
            @click="handleImportChatService"
          >
            导入
          </a-button>
        </a-space>
      </div>

      <a-divider />
    </div>

    <!-- 中间表单 -->
    <div class="pt-6" v-if="!showImportSection">
      <a-form ref="formRef" :model="form" layout="vertical" @submit="saveChatService">
        <a-form-item
          field="fileList"
          hide-label
          :rules="[{ required: true, message: '对话式服务图标不能为空' }]"
        >
          <a-upload
            :limit="1"
            list-type="picture-card"
            accept="image/png, image/jpeg"
            class="!w-auto mx-auto"
            v-model:file-list="form.fileList"
            image-preview
            :custom-request="
              (option: any) => {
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

                return { abort: () => {} }
              }
            "
            :on-before-remove="
              async () => {
                form.icon = ''
                return true
              }
            "
          />
        </a-form-item>
        <a-form-item
          field="name"
          label="对话式服务名称"
          asterisk-position="end"
          :rules="[{ required: true, message: '对话式服务名称不能为空' }]"
        >
          <a-input v-model:model-value="form.name" placeholder="请输入对话式服务名称" />
        </a-form-item>
        <a-form-item field="description" label="对话式服务描述">
          <a-textarea
            v-model:model-value="form.description"
            :auto-size="{ minRows: 8, maxRows: 8 }"
            :max-length="800"
            show-word-limit
            placeholder="请输入关于该对话式服务的描述信息"
          />
        </a-form-item>
        <!-- 底部按钮 -->
        <div class="flex items-center justify-between">
          <a-button type="outline" @click="toggleImportSection">
            <template #icon>
              <icon-import />
            </template>
            导入对话式服务
          </a-button>
          <a-space :size="16">
            <a-button class="rounded-lg" @click="hideModal">取消</a-button>
            <a-button
              :loading="createChatServiceLoading || updateChatServiceLoading"
              type="primary"
              html-type="submit"
              class="rounded-lg"
            >
              保存
            </a-button>
          </a-space>
        </div>
      </a-form>
    </div>
  </a-modal>
</template>

<style scoped></style>
