<script setup lang="ts">
import { cloneDeep } from 'lodash'
import { computed, ref, watch } from 'vue'

const props = defineProps({ visible: { type: Boolean, required: true }, node: { type: Object as any, required: true }, loading: { type: Boolean, required: true } })
const emits = defineEmits(['update:visible', 'updateNode'])
const form = ref<Record<string, any>>({})
const isIteration = computed(() => props.node?.type === 'iteration_container')
const bodyLabel = computed(() => isIteration.value ? '迭代体' : '循环体')

const submit = () => emits('updateNode', {
  id: props.node.id, node_type: isIteration.value ? 'iteration_container' : 'loop_container', title: form.value.title, description: form.value.description,
  ...(isIteration.value
    ? { parallelism: 1, flatten_output: Boolean(form.value.flatten_output) }
    : { repeat_count: Number(form.value.repeat_count), selection_mode: form.value.selection_mode, score_path: form.value.score_path }),
  canvas_width: Number(form.value.canvas_width), canvas_height: Number(form.value.canvas_height),
  body_steps: cloneDeep(form.value.body_steps || []), inputs: cloneDeep(form.value.inputs), outputs: cloneDeep(form.value.outputs),
})
watch(() => props.node, (node: any) => {
  if (!node?.data) return
  form.value = {
    title: node.data.title, description: node.data.description, repeat_count: node.data.repeat_count || 1,
    selection_mode: node.data.selection_mode || 'all', score_path: node.data.score_path || 'score',
    flatten_output: Boolean(node.data.flatten_output),
    canvas_width: node.data.canvas_width || 920, canvas_height: node.data.canvas_height || 360,
    body_steps: cloneDeep(node.data.body_steps || []), inputs: cloneDeep(node.data.inputs || []), outputs: cloneDeep(node.data.outputs || []),
  }
}, { immediate: true })
</script>

<template>
  <div v-if="visible" class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-auto p-3">
    <div class="flex items-center gap-2 mb-2"><a-avatar :size="30" shape="square" class="bg-cyan-600 rounded-lg"><icon-loop /></a-avatar><a-input v-model="form.title" /><a-button type="text" @click="emits('update:visible', false)"><icon-close /></a-button></div>
    <a-textarea v-model="form.description" :auto-size="{ minRows: 2, maxRows: 4 }" :placeholder="`${bodyLabel}说明`" />
    <a-alert class="mt-3" type="info" :show-icon="true">概览节点只表达主流程接口；下方 {{ bodyLabel }} 才是可编辑的本地子画布。子画布不能再嵌套循环、迭代或人工确认节点。</a-alert>
    <a-form layout="vertical" size="mini" class="mt-3" @submit="submit">
      <template v-if="isIteration">
        <a-form-item label="执行方式"><a-input model-value="按输入列表逐项串行执行（MVP 固定）" disabled /></a-form-item>
        <a-form-item label="输出扁平化"><a-switch v-model="form.flatten_output" /></a-form-item>
      </template>
      <template v-else>
        <a-form-item label="循环次数"><a-input-number v-model="form.repeat_count" :min="1" :max="100" /></a-form-item>
        <a-form-item label="结果选择"><a-select v-model="form.selection_mode" :options="[{label:'保留全部',value:'all'},{label:'首个结果',value:'first'},{label:'最后结果',value:'last'},{label:'最高评分',value:'max_score'},{label:'最低评分',value:'min_score'}]" /></a-form-item>
        <a-form-item v-if="['max_score', 'min_score'].includes(form.selection_mode)" label="评分字段路径"><a-input v-model="form.score_path" placeholder="result.score" /></a-form-item>
      </template>
      <div class="grid grid-cols-2 gap-2"><a-form-item label="画布宽度"><a-input-number v-model="form.canvas_width" :min="560" :max="2400" /></a-form-item><a-form-item label="画布高度"><a-input-number v-model="form.canvas_height" :min="240" :max="1600" /></a-form-item></div>
      <a-button html-type="submit" type="primary" long>保存{{ bodyLabel }}设置</a-button>
    </a-form>
  </div>
</template>
