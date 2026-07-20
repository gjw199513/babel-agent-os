<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import {
  chooseCliPolicyFolders,
  getCliPolicy,
  updateCliPolicy,
  type CliPolicy,
} from '@/services/cli-policy'

const props = defineProps<{ chatServiceId: string }>()
const visible = ref(false)
const loading = ref(false)
const selectingFolders = ref(false)
const policy = ref<CliPolicy>({
  version: 1,
  chat_service_id: props.chatServiceId,
  mode: 'workspace_only',
  selected_roots: [],
  grants: [],
})

const load = async () => {
  loading.value = true
  try {
    policy.value = (await getCliPolicy(props.chatServiceId)).data
  } finally {
    loading.value = false
  }
}
const open = async () => {
  visible.value = true
  await load()
}
const chooseFolders = async () => {
  selectingFolders.value = true
  try {
    const response = await chooseCliPolicyFolders(props.chatServiceId)
    const selectedRoots = response.data.selected_roots || []
    if (!selectedRoots.length) return
    policy.value.selected_roots = [...new Set([...policy.value.selected_roots, ...selectedRoots])]
    policy.value.mode = 'selected_roots'
  } finally {
    selectingFolders.value = false
  }
}
const removeRoot = (root: string) => {
  policy.value.selected_roots = policy.value.selected_roots.filter((item) => item !== root)
}
const save = async () => {
  loading.value = true
  try {
    policy.value = (
      await updateCliPolicy(props.chatServiceId, {
        mode: policy.value.mode,
        selected_roots: policy.value.selected_roots,
        grants: policy.value.grants,
      })
    ).data
    Message.success('CLI 权限已保存')
  } finally {
    loading.value = false
  }
}
const reset = () => {
  Modal.warning({
    title: '重置 CLI 权限？',
    content: '当前对话服务将恢复为仅工作区访问，已有授权全部撤销。',
    hideCancel: false,
    onOk: async () => {
      policy.value = (await updateCliPolicy(props.chatServiceId, { reset: true })).data
      Message.success('CLI 权限已重置')
    },
  })
}
onMounted(load)
</script>

<template>
  <a-button size="small" type="outline" class="rounded-lg" @click="open">CLI 权限</a-button>
  <a-modal
    v-model:visible="visible"
    title="CLI 权限"
    :width="620"
    @ok="save"
    @cancel="visible = false"
  >
    <a-alert class="mb-4"
      >默认只允许当前对话服务工作区。CLI
      仍可能在进程内部访问其他资源，本设置是执行前的软权限拦截。</a-alert
    >
    <a-form :model="policy" layout="vertical">
      <a-form-item label="默认文件范围">
        <a-select v-model="policy.mode">
          <a-option value="workspace_only">仅当前工作区</a-option>
          <a-option value="selected_roots">工作区 + 指定目录</a-option>
          <a-option value="global">当前服务全局文件范围</a-option>
        </a-select>
      </a-form-item>
      <a-form-item v-if="policy.mode === 'selected_roots'" label="允许的额外目录">
        <div class="flex flex-col gap-3">
          <div
            class="flex items-center justify-between gap-3 rounded-lg border border-dashed border-gray-200 bg-gray-50 px-3 py-2"
          >
            <div class="min-w-0 text-xs leading-5 text-gray-500">
              从本机选择一个或多个文件夹；仅这些目录及当前工作区可被 CLI 访问。
            </div>
            <a-button
              type="primary"
              size="small"
              class="flex-shrink-0"
              :loading="selectingFolders"
              @click="chooseFolders"
            >
              <template #icon><icon-folder-add /></template>
              选择文件夹
            </a-button>
          </div>
          <a-empty v-if="policy.selected_roots.length === 0" description="尚未选择额外目录" />
          <div v-else class="flex flex-wrap gap-2">
            <a-tag
              v-for="root in policy.selected_roots"
              :key="root"
              closable
              class="max-w-full"
              :title="root"
              @close="removeRoot(root)"
            >
              <span class="inline-block max-w-[420px] truncate align-bottom">{{ root }}</span>
            </a-tag>
          </div>
        </div>
      </a-form-item>
      <a-form-item label="当前服务持续授权">
        <a-empty v-if="policy.grants.length === 0" description="暂无持续授权" />
        <a-list v-else size="small" bordered>
          <a-list-item v-for="(grant, index) in policy.grants" :key="index">
            <span
              >{{ grant.operation || grant.command_hash || 'CLI 操作' }} · {{ grant.scope }} ·
              {{ grant.effect }}</span
            >
          </a-list-item>
        </a-list>
      </a-form-item>
    </a-form>
    <template #footer>
      <a-space>
        <a-button status="danger" @click="reset">重置全部授权</a-button>
        <a-button :loading="loading" type="primary" @click="save">保存</a-button>
      </a-space>
    </template>
  </a-modal>
</template>
