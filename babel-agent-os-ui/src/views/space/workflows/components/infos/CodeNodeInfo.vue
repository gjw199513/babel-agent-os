<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { getReferencedVariables } from '@/utils/helper'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import PythonCodeEditor from '@/components/PythonCodeEditor.vue'

hljs.registerLanguage('python', python)

// 1.定义自定义组件所需数据
const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: {
    type: Object as any,
    required: true,
    default: () => {
      return {}
    },
  },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const form = ref<Record<string, any>>({})
const codeEditorVisible = ref(false)

const highlightedCode = computed(() => {
  const code = String(form.value.code || '')
  if (!code) return '<span class="code-preview-empty">暂未编写代码</span>'
  return hljs.highlight(code, { language: 'python' }).value
})

// 2.定义输入变量引用选项
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})
const variableTypeOptions = [
  { label: 'STRING', value: 'string' },
  { label: 'INT', value: 'int' },
  { label: 'FLOAT', value: 'float' },
  { label: 'BOOLEAN', value: 'boolean' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
]

// 3.定义移除表单字段函数
const removeFormInputField = (idx: number) => {
  form.value?.inputs?.splice(idx, 1)
}

// 4.定义表单添加输出变量函数
const addFormOutputField = () => {
  form.value?.outputs.push({
    name: '',
    description: '',
    required: true,
    type: 'string',
    value: {
      type: 'generated',
      content: '',
    },
    meta: {},
  })
  Message.success('新增输出字段成功')
}

// 5.定义表单移除输出变量函数
const removeFormOutputField = (idx: number) => {
  form.value?.outputs.splice(idx, 1)
}

// 4.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 4.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 4.2 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs)

  // 4.3 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    code: form.value.code,
    inputs: cloneInputs.map((input: any) => {
      return {
        name: input.name,
        description: '',
        required: true,
        type: input.type === 'ref' ? 'string' : input.type,
        value: {
          type: input.type === 'ref' ? 'ref' : 'literal',
          content:
            input.type === 'ref'
              ? {
                  ref_node_id: input.ref.split('/')[0] || '',
                  ref_var_name: input.ref.split('/')[1] || '',
                }
              : input.content,
        },
        meta: {},
      }
    }),
    outputs: cloneDeep(form.value.outputs),
  })
}

// 5.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneInputs = cloneDeep(newNode.data.inputs)
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      code: newNode.data.code,
      inputs: cloneInputs.map((input: any) => {
        // 5.1 计算引用的变量值信息
        const ref =
          input.value.type === 'ref'
            ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
            : ''
        // 5.2 判断引用的变量值信息是否存在
        let refExists = false
        if (input.value.type === 'ref') {
          for (const inputRefOption of inputRefOptions.value) {
            for (const option of inputRefOption.options) {
              if (option.value === ref) {
                refExists = true
                break
              }
            }
          }
        }
        return {
          name: input.name, // 变量名
          type: input.value.type === 'literal' ? input.type : 'ref', // 数据类型(涵盖ref/string/int/float/boolean
          content: input.value.type === 'literal' ? input.value.content : null, // 变量值内容
          ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用节点id+引用变量名
        }
      }),
      outputs: cloneDeep(newNode.data.outputs),
    }
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="llm-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-cyan-500 rounded-lg flex-shrink-0">
          <icon-code />
        </a-avatar>
        <a-input
          v-model:model-value="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button
        type="text"
        size="mini"
        class="!text-gray700 flex-shrink-0"
        @click="() => emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- 描述信息 -->
    <a-textarea
      :auto-size="{ minRows: 3, maxRows: 5 }"
      v-model="form.description"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <!-- 分隔符 -->
    <a-divider class="my-2" />
    <!-- 表单信息 -->
    <a-form size="mini" :model="form" layout="vertical" @submit="onSubmit">
      <!-- 输入参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入参数</div>
            <WorkflowHoverHint content="代码运行的输入变量。代码中可以直接引用此处添加的变量。">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.inputs"
            :type-options="variableTypeOptions"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
          />
        </div>
        <div v-for="(input, idx) in form?.inputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.inputs[idx]"
            :type-options="variableTypeOptions"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            @remove="removeFormInputField(idx)"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.inputs.length <= 0" class="my-4">该节点暂无输入数据</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- 代码 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">代码</div>
            <WorkflowHoverHint content="需要在后端执行的源代码，函数名为main，参数固定为params。">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
        </div>
        <a-form-item field="code" hide-label hide-asterisk required>
          <div class="code-preview">
            <div class="code-preview__toolbar">
              <div class="code-preview__file">
                <span class="code-preview__python-mark">Py</span>
                <span>main.py</span>
                <span class="code-preview__readonly">只读预览</span>
              </div>
              <a-button
                type="primary"
                size="small"
                class="code-preview__open-button"
                @click.stop="codeEditorVisible = true"
              >
                <template #icon>
                  <icon-fullscreen />
                </template>
                查看全部代码
              </a-button>
            </div>
            <div class="code-preview__scroll" aria-label="代码只读预览">
              <pre><code v-html="highlightedCode" /></pre>
            </div>
            <div class="code-preview__footer">
              <span>Python</span>
              <span>点击“查看全部代码”进入全屏编辑器</span>
            </div>
          </div>
        </a-form-item>
      </div>
      <a-divider class="my-4" />
      <!-- 输出参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输出参数</div>
            <WorkflowHoverHint
              content="代码运行后的输出变量。此处的变量名、变量类型必须与代码中 return 结果一致。"
            >
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <a-button
            type="text"
            size="mini"
            class="!text-gray-700"
            @click="() => addFormOutputField()"
          >
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>
        <div v-for="(output, idx) in form?.outputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.outputs[idx]"
            :type-options="variableTypeOptions"
            :editable-name="true"
            :show-mode="false"
            :show-value="false"
            @remove="removeFormOutputField(idx)"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.outputs?.length <= 0" class="my-4">该节点暂无输出数据</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- 保存按钮 -->
      <a-button
        :loading="props.loading"
        type="primary"
        size="small"
        html-type="submit"
        long
        class="rounded-lg"
      >
        保存
      </a-button>
    </a-form>
    <PythonCodeEditor
      v-if="codeEditorVisible"
      v-model:visible="codeEditorVisible"
      v-model:code="form.code"
    />
  </div>
</template>

<style>
#llm-node-info {
  .arco-select-option-content {
    font-size: 12px !important;
  }

  .code-preview {
    overflow: hidden;
    border: 1px solid #b8c4ff;
    border-radius: 12px;
    background: #101827;
    box-shadow: 0 8px 24px rgb(35 49 94 / 10%);
  }

  .code-preview__toolbar,
  .code-preview__footer,
  .code-preview__file {
    display: flex;
    align-items: center;
  }

  .code-preview__toolbar {
    min-height: 42px;
    justify-content: space-between;
    gap: 12px;
    padding: 0 12px;
    border-bottom: 1px solid #273750;
    background: #172235;
  }

  .code-preview__file {
    min-width: 0;
    gap: 8px;
    color: #e2e8f0;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 700;
  }

  .code-preview__python-mark {
    display: grid;
    width: 22px;
    height: 22px;
    place-items: center;
    border-radius: 5px;
    background: #3776ab;
    color: white;
    font-size: 9px;
    font-weight: 800;
  }

  .code-preview__readonly {
    padding: 3px 6px;
    border: 1px solid #3b506f;
    border-radius: 4px;
    color: #9fb5d2;
    font-family: inherit;
    font-size: 10px;
    font-weight: 500;
  }

  .code-preview__open-button {
    flex-shrink: 0;
    border-color: #6680ff !important;
    background: #3155ff !important;
    color: #fff !important;
    font-weight: 700;
  }

  .code-preview__open-button:hover {
    border-color: #9aaaff !important;
    background: #4868ff !important;
  }

  .code-preview__scroll {
    max-height: 300px;
    overflow: auto;
    padding: 14px 16px;
    color: #d8dee9;
  }

  .code-preview pre {
    margin: 0;
    white-space: pre;
    font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
    font-size: 12px;
    line-height: 1.7;
  }

  .code-preview code {
    font-family: inherit;
  }

  .code-preview :deep(.hljs-keyword),
  .code-preview :deep(.hljs-built_in) {
    color: #c792ea;
  }

  .code-preview :deep(.hljs-title.function_),
  .code-preview :deep(.hljs-title) {
    color: #82aaff;
  }

  .code-preview :deep(.hljs-string) {
    color: #c3e88d;
  }

  .code-preview :deep(.hljs-number) {
    color: #f78c6c;
  }

  .code-preview :deep(.hljs-comment) {
    color: #77849b;
  }

  .code-preview-empty {
    color: #77849b;
  }

  .code-preview__footer {
    justify-content: space-between;
    gap: 12px;
    padding: 7px 12px;
    border-top: 1px solid #273750;
    color: #91a1ba;
    font-size: 10px;
  }

  @media (max-width: 480px) {
    .code-preview__toolbar {
      align-items: flex-start;
      flex-direction: column;
      padding: 10px 12px;
    }

    .code-preview__footer span:last-child {
      display: none;
    }
  }
}
</style>
