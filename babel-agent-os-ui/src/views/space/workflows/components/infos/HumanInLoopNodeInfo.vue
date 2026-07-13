<script setup lang="ts">
import { cloneDeep } from 'lodash'
import { ref, watch } from 'vue'
const props = defineProps({ visible: { type: Boolean, required: true }, node: { type: Object as any, required: true }, loading: { type: Boolean, required: true } })
const emits = defineEmits(['update:visible', 'updateNode'])
const form = ref<Record<string, any>>({})
const submit = () => emits('updateNode', { id: props.node.id, node_type: 'human_in_loop', title: form.value.title, description: form.value.description, prompt: form.value.prompt, action_summary: form.value.action_summary, inputs: cloneDeep(form.value.inputs), outputs: cloneDeep(form.value.outputs) })
watch(() => props.node, (node: any) => { if (node?.data) form.value = { title: node.data.title, description: node.data.description, prompt: node.data.prompt, action_summary: node.data.action_summary, inputs: cloneDeep(node.data.inputs || []), outputs: cloneDeep(node.data.outputs || []) } }, { immediate: true })
</script>

<template>
  <div v-if="visible" class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-auto p-3">
    <div class="flex items-center gap-2 mb-2"><a-avatar :size="30" shape="square" class="bg-amber-600 rounded-lg"><icon-user /></a-avatar><a-input v-model="form.title" /><a-button type="text" @click="emits('update:visible', false)"><icon-close /></a-button></div>
    <a-form layout="vertical" size="mini" @submit="submit">
      <a-form-item label="操作摘要"><a-input v-model="form.action_summary" placeholder="例如：向外部系统发送文件" /></a-form-item>
      <a-form-item label="确认提示"><a-textarea v-model="form.prompt" :auto-size="{ minRows: 3, maxRows: 6 }" /></a-form-item>
      <div class="rounded-lg bg-amber-50 p-3 text-xs text-amber-900 mb-3">未收到明确批准时，运行会安全停止在此节点，后续节点不会被执行。</div>
      <a-button html-type="submit" type="primary" long>保存节点</a-button>
    </a-form>
  </div>
</template>
