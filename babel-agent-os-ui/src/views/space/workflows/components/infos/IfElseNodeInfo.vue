<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { v4 as uuidv4 } from 'uuid'
import { getReferencedVariables } from '@/utils/helper'
import { Message, type ValidatedError } from '@arco-design/web-vue'

// 定义条件配置类型
interface ConditionConfig {
  variable_name: string
  condition_type: string
  value: string
  operator: string
  branch_type: string
  group_index?: number
  source_handle_id?: string
}

// 定义输入变量类型
interface InputVariable {
  name: string
  type: string // 'ref' or data type like 'string'
  content?: any // Value for literal types
  ref?: string // Reference string like 'nodeId/varName'
}

// 为ELIF条件集添加一个自增ID
let elifGroupIdCounter = 0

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
const form = ref<{
  id?: string
  type?: string
  title?: string
  description?: string
  inputs?: InputVariable[] // Ensure inputs is typed as an array
  classes?: ConditionConfig[]
  else_source_handle_id?: string
  outputs?: any[]
}>({ inputs: [], classes: [] }) // Initialize inputs as an empty array

const { nodes, edges } = useVueFlow()

// 2.定义节点可引用的变量选项
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// Function to add a new input field
const addInput = () => {
  if (!form.value.inputs) {
    form.value.inputs = [] // Initialize if undefined
  }
  form.value.inputs.push({ name: '', type: 'ref', ref: '' }) // Default to reference type
  Message.success('新增输入字段成功')
}

// Function to remove an input field by index
const removeInput = (idx: number) => {
  if (form.value.inputs) {
    form.value.inputs.splice(idx, 1)
  }
}

// 获取IF条件列表 -> 获取IF Class列表
const getIfClasses = computed(() => {
  return form.value?.classes?.filter((cond: ConditionConfig) => cond.branch_type === 'if') || []
})

// 获取所有ELIF条件组 -> 获取所有ELIF Class组
const getElifClassesGroups = computed(() => {
  // 只选择ELIF类型的条件
  const elifConditions =
    form.value?.classes?.filter((cond: ConditionConfig) => cond.branch_type === 'elif') || []

  // 检查是否存在group_index未定义的条件
  const missingGroupIndex = elifConditions.filter(
    (c: ConditionConfig) => c.group_index === undefined,
  )
  if (missingGroupIndex.length > 0) {
    elifGroupIdCounter = elifGroupIdCounter || 0
    missingGroupIndex.forEach((cond: ConditionConfig) => {
      cond.group_index = elifGroupIdCounter++
    })
  }

  // 按group_index分组
  const groups: Record<string, ConditionConfig[]> = {}
  elifConditions.forEach((cond: ConditionConfig) => {
    const groupIndex = String(cond.group_index)
    if (!groups[groupIndex]) {
      groups[groupIndex] = []
    }
    groups[groupIndex].push(cond)
  })

  // 返回分组后的条件列表
  const result = Object.entries(groups)
    .sort(([a], [b]) => parseInt(a) - parseInt(b))
    .map(([groupIndex, conditions]) => conditions)

  return result
})

// 获取最大的组索引 -> 获取最大的 Class 组索引
const getMaxClassGroupIndex = computed(() => {
  let maxIndex = -1
  form.value?.classes?.forEach((cond: ConditionConfig) => {
    if (cond.branch_type === 'elif' && cond.group_index !== undefined) {
      maxIndex = Math.max(maxIndex, cond.group_index)
    }
  })
  return maxIndex
})

// 3.定义添加条件到IF -> 添加IF Class
const addIfClass = () => {
  const ifClasses = getIfClasses.value
  const operator = ifClasses.length > 0 ? ifClasses[0].operator : 'and'

  form.value?.classes.push({
    variable_name: '',
    condition_type: 'contains',
    value: '',
    operator: operator,
    branch_type: 'if',
    source_handle_id: uuidv4(),
  })

  Message.success('新增IF条件成功')
}

// 4.定义从IF移除条件 -> 移除IF Class
const removeIfClass = (idx: number) => {
  const ifClasses = getIfClasses.value
  const condToRemove = ifClasses[idx]
  const indexToRemove = form.value?.classes.findIndex((c: ConditionConfig) => c === condToRemove)

  if (indexToRemove !== -1) {
    form.value?.classes.splice(indexToRemove, 1)
  }
}

// 5.定义添加ELIF条件组 -> 添加ELIF Class组
const addElifClassGroup = () => {
  if (elifGroupIdCounter === undefined) {
    elifGroupIdCounter = 0
  }
  const newGroupIndex = elifGroupIdCounter++
  const newCondition = {
    variable_name: '',
    condition_type: 'contains',
    value: '',
    operator: 'and',
    branch_type: 'elif',
    group_index: newGroupIndex,
    source_handle_id: uuidv4(),
  }
  const currentClasses = [...(form.value?.classes || [])]
  currentClasses.push(newCondition)
  form.value.classes = currentClasses
  Message.success('新增ELIF条件集成功')
}

// 6.定义移除ELIF条件组 -> 移除ELIF Class组
const removeElifClassGroup = (groupIdx: number) => {
  const elifGroup = getElifClassesGroups.value[groupIdx]
  if (elifGroup && elifGroup.length > 0) {
    // 找到组的group_index
    const groupIndex = elifGroup[0].group_index

    // 移除该组的所有条件
    form.value.classes = form.value.classes.filter((cond: ConditionConfig) => {
      return !(cond.branch_type === 'elif' && cond.group_index === groupIndex)
    })
  }
}

// 7.添加条件到ELIF组 -> 添加ELIF Class
const addElifClass = (groupIdx: number) => {
  const elifGroups = getElifClassesGroups.value
  if (groupIdx >= elifGroups.length) {
    Message.error('无法添加条件，组索引无效')
    return
  }
  const targetGroup = elifGroups[groupIdx]
  if (!targetGroup || targetGroup.length === 0) {
    Message.error('无法添加条件，目标组无效')
    return
  }
  const groupIndex = targetGroup[0].group_index
  const operator = targetGroup[0].operator
  const newCondition = {
    variable_name: '',
    condition_type: 'contains',
    value: '',
    operator: operator,
    branch_type: 'elif',
    group_index: groupIndex,
    source_handle_id: uuidv4(),
  }
  form.value.classes = [...(form.value.classes || []), newCondition]
  Message.success('新增ELIF条件成功')
}

// 8.从ELIF组移除条件 -> 移除ELIF Class
const removeElifClass = (groupIdx: number, condIdx: number) => {
  const elifGroup = getElifClassesGroups.value[groupIdx]
  if (elifGroup && elifGroup.length > condIdx) {
    const condToRemove = elifGroup[condIdx]
    const indexToRemove = form.value?.classes.findIndex((c: ConditionConfig) => c === condToRemove)

    if (indexToRemove !== -1) {
      form.value?.classes.splice(indexToRemove, 1)
    }
  }
}

// 更新操作符 - 同一组内所有条件
const updateOperator = (conditions: ConditionConfig[], value: string) => {
  conditions.forEach((cond) => {
    cond.operator = value
  })
}

// 获取变量类型的条件操作符
const getConditionOperators = (variableName: string) => {
  // 定义操作符常量
  const STRING_OPERATORS = [
    { label: '包含', value: 'contains' },
    { label: '不包含', value: 'not_contains' },
    { label: '开始是', value: 'start_with' },
    { label: '结束是', value: 'end_with' },
    { label: '是', value: 'is' },
    { label: '不是', value: 'is_not' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ];

  const NUMBER_OPERATORS = [
    { label: '等于 (=)', value: '==' },
    { label: '不等于 (!=)', value: '!=' },
    { label: '大于 (>)', value: '>' },
    { label: '小于 (<)', value: '<' },
    { label: '大于等于 (>=)', value: '>=' },
    { label: '小于等于 (<=)', value: '<=' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ];

  const BOOLEAN_OPERATORS = [
    { label: '是', value: 'is' },
    { label: '不是', value: 'is_not' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ];

  if (!variableName) {
    return STRING_OPERATORS; // 默认返回字符串操作符
  }

  // 查找选中的变量
  const selectedInput = form.value?.inputs?.find(input => input.name === variableName);
  if (!selectedInput) {
    return STRING_OPERATORS; // 默认返回字符串操作符
  }

  // 确定变量类型
  let varType = '';

  if (selectedInput.type === 'ref' && selectedInput.ref) {
    // 如果是引用类型，从引用的变量获取类型
    const refOption = inputRefOptions.value
      .flatMap(group => group.options)
      .find(opt => opt.value === selectedInput.ref);

    varType = refOption?.type?.toLowerCase() || '';
  } else {
    // 直接使用变量自身类型
    varType = selectedInput.type.toLowerCase();
  }

  // 处理列表类型，提取元素类型
  if (varType.startsWith('list[')) {
    const elementType = varType.substring(5, varType.length - 1);
    varType = elementType; // 使用列表元素类型来确定操作符
  }

  // 更精确地检测数字类型
  if (
    varType === 'int' ||
    varType === 'integer' ||
    varType === 'float' ||
    varType === 'number' ||
    varType.includes('int') ||
    varType.includes('float') ||
    varType.includes('number')
  ) {
    return NUMBER_OPERATORS;
  } else if (
    varType === 'bool' ||
    varType === 'boolean' ||
    varType.includes('bool')
  ) {
    return BOOLEAN_OPERATORS;
  }

  // 当无法确定类型或类型为字符串时使用字符串操作符
  return STRING_OPERATORS;
};

// 确定是否显示条件值输入框
const showConditionValueInput = (operatorType: string) => {
  return !['is_empty', 'is_not_empty'].includes(operatorType);
};

// 9.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 9.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 9.2 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs || [])
  const cloneClasses = cloneDeep(form.value.classes)
  const else_source_handle_id = form.value.else_source_handle_id // Get the else handle id

  // 9.3 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    classes: cloneClasses,
    else_source_handle_id: else_source_handle_id, // Include else handle id
    inputs: cloneInputs.map((input: InputVariable) => {
      let valueType = 'literal'
      let valueContent: any = input.content
      let inputType = input.type

      if (input.type === 'ref') {
        valueType = 'ref'
        valueContent = {
          ref_node_id: input.ref?.split('/')[0] || '',
          ref_var_name: input.ref?.split('/')[1] || '',
        }
        inputType = 'string'
      }

      return {
        name: input.name,
        description: '',
        required: true,
        type: inputType,
        value: {
          type: valueType,
          content: valueContent,
        },
        meta: {},
      }
    }),
    outputs: cloneDeep(form.value.outputs),
  })
}

// 10.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneNodeInputs = cloneDeep(newNode.data.inputs || [])
    let classes: ConditionConfig[] = []
    let else_source_handle_id = newNode.data.else_source_handle_id

    // 只处理新的 classes 格式
    if (newNode.data.classes && Array.isArray(newNode.data.classes)) {
      classes = cloneDeep(newNode.data.classes)
      classes.forEach((cond: ConditionConfig) => {
        if (!cond.branch_type) { cond.branch_type = 'if' } // Default branch type
        if (!cond.source_handle_id) { cond.source_handle_id = uuidv4() } // Ensure handle id exists
      })
    }
    // Note: Removed logic for handling old data formats (conditions, elifConditions)

    // 确保至少有一个IF条件
    if (!classes.some((cond) => cond.branch_type === 'if')) {
      classes.push({
        variable_name: '',
        condition_type: 'contains',
        value: '',
        operator: 'and',
        branch_type: 'if',
        source_handle_id: uuidv4(),
      })
    }

    // 初始化elifGroupIdCounter
    const maxGroupIndex = classes.reduce((max, cond) => {
      if (cond.branch_type === 'elif' && cond.group_index !== undefined) { return Math.max(max, cond.group_index); }
      return max;
    }, -1);
    elifGroupIdCounter = maxGroupIndex + 1;

    // Ensure else_source_handle_id exists
    if (!else_source_handle_id) { else_source_handle_id = uuidv4(); }

    // --- Process Inputs ---
    const processedInputs = cloneNodeInputs.map((input: any): InputVariable => {
        const ref = input.value?.type === 'ref' ? `${input.value.content?.ref_node_id}/${input.value.content?.ref_var_name}` : '';
        let refExists = false;
        if (input.value?.type === 'ref') {
          refExists = inputRefOptions.value.some(group => group.options.some(opt => opt.value === ref));
        }
        return {
          name: input.name || '',
          type: input.value?.type === 'literal' ? (input.type || 'string') : 'ref',
          content: input.value?.type === 'literal' ? input.value.content : undefined,
          ref: input.value?.type === 'ref' && refExists ? ref : undefined,
        };
      });
    // --- End Process Inputs ---

    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      inputs: processedInputs,
      classes: classes,
      else_source_handle_id: else_source_handle_id,
      outputs: newNode.data.outputs || [{ name: 'result', type: 'string', value: { type: 'generated', content: '' } }],
    }
  },
  { immediate: true, deep: true },
)

// Initialize inputs array if it's somehow undefined after watch
onMounted(() => {
  if (!form.value.inputs) {
    form.value.inputs = []
  }
})

// 监听条件变量名称变化，自动设置合适的条件类型
watch(() => form.value?.classes, (newClasses) => {
  if (!newClasses) return;

  newClasses.forEach(condition => {
    if (condition.variable_name) {
      const operators = getConditionOperators(condition.variable_name);
      // 如果当前条件类型不在新的操作符列表中，则重置为第一个合法的条件类型
      const validOperator = operators.find(op => op.value === condition.condition_type);
      if (!validOperator && operators.length > 0) {
        condition.condition_type = operators[0].value;
      }
    }
  });
}, { deep: true });
</script>

<template>
  <div
    v-if="props.visible"
    id="ifelse-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-blue-700 rounded-lg flex-shrink-0">
          <icon-branch />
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
      <!-- 输入数据 (Modified Section) -->
      <div class="flex flex-col gap-2 mb-4">
        <!-- 标题 & 新增按钮 -->
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入数据</div>
            <a-tooltip content="节点执行所需的外部输入或对其他节点输出的引用。">
              <icon-question-circle />
            </a-tooltip>
          </div>
          <a-button type="text" size="mini" class="!text-gray-700" @click="addInput">
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>

        <!-- 表头 (可选) -->
        <div
          v-if="form.inputs && form.inputs.length > 0"
          class="flex items-center gap-1 text-xs text-gray-500 mb-1"
        >
          <div class="w-[30%]">参数名</div>
          <div class="w-[30%]">类型</div>
          <div class="w-[32%]">值/引用</div>
          <div class="w-[8%] text-right"></div>
        </div>

        <!-- 输入行循环 -->
        <div v-for="(input, idx) in form.inputs" :key="idx" class="flex items-center gap-1">
          <div class="w-[30%] flex-shrink-0">
            <a-input v-model="input.name" size="mini" placeholder="参数名" class="!px-2" />
          </div>
          <div class="w-[30%] flex-shrink-0">
            <a-select
              size="mini"
              v-model="input.type"
              class="px-2"
              :options="[{ label: '引用', value: 'ref' }]"
            />
            <!-- Simplified type - IfElse likely only needs references -->
            <!-- Add other types if needed: { label: 'STRING', value: 'string' } etc. -->
          </div>
          <div class="w-[32%] flex-shrink-0">
            <a-select
              v-if="input.type === 'ref'"
              placeholder="选择引用变量"
              size="mini"
              tag-nowrap
              v-model="input.ref"
              :options="inputRefOptions"
              allow-search
            />
            <!-- Add input for literal values if needed -->
            <!-- <a-input v-else size="mini" v-model="input.content" placeholder="值" /> -->
          </div>
          <div class="w-[8%] text-right">
            <icon-minus-circle
              class="text-gray-500 hover:text-gray-700 cursor-pointer flex-shrink-0"
              @click="() => removeInput(idx)"
            />
          </div>
        </div>

        <!-- 空数据状态 -->
        <a-empty v-if="!form.inputs || form.inputs.length === 0" class="my-2">
          <template #image>
            <icon-exclamation-circle-fill />
          </template>
          该节点暂无输入数据
        </a-empty>
      </div>

      <!-- IF条件配置 -> IF Class 配置 -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">IF条件</div>
            <a-tooltip content="设置条件以控制工作流路径，满足条件时执行IF分支，否则执行ELSE分支。">
              <icon-question-circle />
            </a-tooltip>
          </div>
        </div>

        <!-- 条件列表 -> IF Class列表 -->
        <div
          v-for="(condition, idx) in getIfClasses"
          :key="condition.source_handle_id || idx"
          class="bg-white border p-3 rounded-xl mb-2"
        >
          <!-- 条件标题&操作按钮 -->
          <div class="flex items-center justify-between mb-2">
            <div class="font-bold text-gray-700">条件{{ idx + 1 }}</div>
            <a-button
              type="text"
              size="mini"
              class="!text-gray-700"
              @click="() => removeIfClass(idx)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>

          <!-- 条件配置 -->
          <div class="flex items-center gap-2 mb-2">
            <a-select
              v-model="condition.variable_name"
              placeholder="选择变量"
              style="width: 120px"
              @change="() => {
                // 重置条件类型为选定变量类型的默认操作符
                const operators = getConditionOperators(condition.variable_name);
                if (operators && operators.length > 0) {
                  condition.condition_type = operators[0].value;
                }
              }"
            >
              <a-option v-for="inputVar in form.inputs" :key="inputVar.name" :value="inputVar.name">
                {{ inputVar.name }}
              </a-option>
            </a-select>

            <a-select
              v-model="condition.condition_type"
              placeholder="条件类型"
              style="width: 120px"
              :options="getConditionOperators(condition.variable_name)"
            >
            </a-select>

            <a-input
              v-model="condition.value"
              placeholder="比较值"
              v-if="showConditionValueInput(condition.condition_type)"
            />
          </div>
        </div>

        <!-- 添加条件按钮 -> 添加 IF Class 按钮 -->
        <div class="px-0 py-1">
          <a-button
            type="dashed"
            size="mini"
            block
            class="mb-3 py-2 bg-gray-50 hover:bg-gray-100 text-gray-500 rounded-lg border border-gray-200 w-full"
            @click="() => addIfClass()"
          >
            <template #icon>
              <icon-plus />
            </template>
            添加条件
          </a-button>
        </div>

        <!-- 多条件操作符 -> 多 IF Class 操作符 -->
        <div v-if="getIfClasses.length > 1" class="mb-2">
          <a-radio-group
            v-model="getIfClasses[0].operator"
            @change="(val: string | number | boolean) => updateOperator(getIfClasses, String(val))"
          >
            <a-radio value="and">AND (全部满足)</a-radio>
            <a-radio value="or">OR (任一满足)</a-radio>
          </a-radio-group>
        </div>

        <!-- 空数据状态 -->
        <a-empty v-if="getIfClasses.length <= 0" class="my-4">请添加IF条件</a-empty>
      </div>

      <a-divider class="my-4" />

      <!-- ELIF条件配置 -> ELIF Class 配置 -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">ELIF条件</div>
            <a-tooltip content="当IF条件不满足但ELIF条件满足时执行对应分支">
              <icon-question-circle />
            </a-tooltip>
          </div>
        </div>

        <!-- ELIF条件集合列表 -> ELIF Class组列表 -->
        <div
          v-for="(elifGroup, groupIdx) in getElifClassesGroups"
          :key="elifGroup[0]?.group_index ?? groupIdx"
          class="bg-white border-2 border-purple-100 p-3 rounded-xl mb-3"
        >
          <!-- ELIF集标题 -->
          <div class="flex items-center justify-between mb-2">
            <div class="font-bold text-gray-700">ELIF条件集{{ groupIdx + 1 }}</div>
            <a-button
              type="text"
              size="mini"
              class="!text-gray-700"
              @click="() => removeElifClassGroup(groupIdx)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>

          <!-- ELIF条件项列表 -->
          <div
            v-for="(condition, condIdx) in elifGroup"
            :key="condition.source_handle_id || condIdx"
            class="bg-white border p-3 rounded-xl mb-2"
          >
            <!-- 条件标题 & 删除按钮 -->
            <div class="flex items-center justify-between mb-2">
              <div class="font-bold text-gray-700">条件{{ condIdx + 1 }}</div>
              <a-button
                type="text"
                size="mini"
                class="!text-gray-700"
                @click="() => removeElifClass(groupIdx, condIdx)"
              >
                <template #icon>
                  <icon-delete />
                </template>
              </a-button>
            </div>

            <!-- 条件配置 -->
            <div class="flex items-center gap-2 mb-2">
              <!-- Ensure this dropdown uses form.inputs -->
              <a-select
                v-model="condition.variable_name"
                placeholder="选择变量"
                style="width: 120px"
                @change="() => {
                  // 重置条件类型为选定变量类型的默认操作符
                  const operators = getConditionOperators(condition.variable_name);
                  if (operators && operators.length > 0) {
                    condition.condition_type = operators[0].value;
                  }
                }"
              >
                <a-option
                  v-for="inputVar in form.inputs"
                  :key="inputVar.name"
                  :value="inputVar.name"
                >
                  {{ inputVar.name }}
                </a-option>
              </a-select>
              <a-select
                v-model="condition.condition_type"
                placeholder="条件类型"
                style="width: 120px"
                :options="getConditionOperators(condition.variable_name)"
              >
              </a-select>
              <a-input
                v-model="condition.value"
                placeholder="比较值"
                v-if="showConditionValueInput(condition.condition_type)"
              />
            </div>
          </div>

          <!-- 添加ELIF条件按钮 -->
          <div class="px-0 py-1">
            <a-button
              type="dashed"
              size="mini"
              block
              class="mb-3 py-2 bg-gray-50 hover:bg-gray-100 text-gray-500 rounded-lg border border-gray-200 w-full"
              @click="() => addElifClass(groupIdx)"
            >
              <template #icon>
                <icon-plus />
              </template>
              添加条件
            </a-button>
          </div>

          <!-- ELIF内多条件操作符 -->
          <div v-if="elifGroup.length > 1" class="mb-2">
            <a-radio-group
              v-model="elifGroup[0].operator"
              @change="(val: string | number | boolean) => updateOperator(elifGroup, String(val))"
            >
              <a-radio value="and">AND (全部满足)</a-radio>
              <a-radio value="or">OR (任一满足)</a-radio>
            </a-radio-group>
          </div>
        </div>

        <!-- 添加ELIF条件集按钮 -> 添加 ELIF Class组 按钮 -->
        <div class="px-0 py-1">
          <a-button
            type="outline"
            size="mini"
            block
            class="mb-3 py-2 rounded-lg w-full"
            @click="addElifClassGroup"
          >
            <template #icon>
              <icon-plus />
            </template>
            添加ELIF条件集
          </a-button>
        </div>

        <!-- 空数据状态 -->
        <a-empty v-if="getElifClassesGroups.length <= 0" class="my-4">ELIF条件为可选项</a-empty>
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
  </div>
</template>

<style scoped>
/* Add any specific styles if needed */
</style>
