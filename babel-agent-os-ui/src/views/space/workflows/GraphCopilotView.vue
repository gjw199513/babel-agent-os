<script setup lang="ts">
import { computed, ref } from 'vue'
import { Message } from '@arco-design/web-vue'

type PatchOperation = {
  id: string
  type: 'add' | 'modify' | 'connect'
  target: string
  summary: string
  detail: string
}

type RiskLevel = 'low' | 'medium' | 'high'

const intent = ref('失败时增加一次重试，并在最终输出前加入校验')
const generating = ref(false)
const confirmed = ref(false)

const patchOperations = ref<PatchOperation[]>([
  {
    id: 'op-1',
    type: 'add',
    target: 'Retry Guard',
    summary: '新增失败重试节点',
    detail: '在工具调用失败后追加一次可配置重试，避免短暂网络或模型异常直接终止流程。',
  },
  {
    id: 'op-2',
    type: 'add',
    target: 'Output Validator',
    summary: '新增输出校验规则',
    detail: '在最终回复写入或发布前增加结构和内容校验，避免不完整结果进入后续动作。',
  },
  {
    id: 'op-3',
    type: 'connect',
    target: 'LLM Summary -> Output Validator -> End',
    summary: '调整主链路连线',
    detail: '将总结节点输出接入校验步骤，再进入结束节点，保留原始输出变量。',
  },
])

const riskLevel = ref<RiskLevel>('medium')
const activeNode = ref('Output Validator')

const operationMeta = computed<Record<PatchOperation['type'], { label: string; color: string }>>(
  () => ({
    add: { label: '新增', color: 'green' },
    modify: { label: '修改', color: 'arcoblue' },
    connect: { label: '连线', color: 'purple' },
  }),
)

const riskMeta = computed<Record<RiskLevel, { label: string; color: string; text: string }>>(
  () => ({
    low: {
      label: '低风险',
      color: 'green',
      text: '仅影响当前草稿结构，不涉及外部写入或付费工具。',
    },
    medium: {
      label: '中风险',
      color: 'orange',
      text: '会改变主执行链路，需要重新跑下游节点验证输出。',
    },
    high: {
      label: '高风险',
      color: 'red',
      text: '包含外部副作用、权限升级或发布状态变化，必须二次确认。',
    },
  }),
)

const canGenerate = computed(() => intent.value.trim().length > 0)

const generatePatch = async () => {
  if (!canGenerate.value) {
    Message.warning('请先输入你想修改工作流的意图')
    return
  }

  generating.value = true
  confirmed.value = false
  window.setTimeout(() => {
    const text = intent.value.trim()
    const needsRetry = text.includes('重试') || text.includes('失败')
    const needsSplit = text.includes('拆') || text.includes('分开')

    patchOperations.value = [
      needsRetry
        ? {
            id: 'op-retry',
            type: 'add',
            target: 'Retry Guard',
            summary: '新增失败重试节点',
            detail: '在不稳定步骤后增加一次重试保护，并记录失败原因供调试面板查看。',
          }
        : {
            id: 'op-observe',
            type: 'modify',
            target: 'Debug Trace',
            summary: '补充运行诊断信息',
            detail: '为关键节点增加可读的输入输出摘要，便于 Copilot 后续定位问题。',
          },
      text.includes('校验') || text.includes('检查')
        ? {
            id: 'op-validate',
            type: 'add',
            target: 'Output Validator',
            summary: '新增输出校验规则',
            detail: '在高价值输出进入下一步之前增加校验，阻止不完整或不符合格式的结果继续传播。',
          }
        : {
            id: 'op-policy',
            type: 'modify',
            target: 'LLM Summary',
            summary: '收紧输出规则',
            detail: '将用户意图转成节点提示词约束，减少不符合业务口径的输出。',
          },
      needsSplit
        ? {
            id: 'op-split',
            type: 'connect',
            target: 'Search -> Extract -> Summary',
            summary: '拆分检索与总结链路',
            detail: '把检索、字段抽取和总结拆成三个节点，便于单独调试和复用。',
          }
        : {
            id: 'op-route',
            type: 'connect',
            target: 'Main Chain',
            summary: '更新主链路连线',
            detail: '按新增节点调整执行顺序，并保留原有入口和结束节点。',
          },
    ]
    riskLevel.value = needsRetry ? 'medium' : 'low'
    activeNode.value = patchOperations.value[1]?.target || patchOperations.value[0].target
    generating.value = false
    Message.success('已生成 Graph Patch 预览')
  }, 480)
}

const confirmPatch = () => {
  confirmed.value = true
  Message.success('Patch 已确认。当前页面为前端原型，暂未写入真实工作流。')
}
</script>

<template>
  <div class="graph-copilot h-full overflow-auto pb-8">
    <section class="copilot-header">
      <div class="min-w-0">
        <div class="mb-2 flex items-center gap-2">
          <a-avatar shape="square" :size="34" class="rounded-lg bg-slate-900">
            <icon-mind-mapping />
          </a-avatar>
          <a-tag color="arcoblue">AgentOS</a-tag>
          <a-tag color="orange">前端原型</a-tag>
        </div>
        <h1>Graph Copilot</h1>
        <p>
          把自然语言改图需求转成可确认的 Graph Patch。Copilot 只能提出补丁，不能直接改动工作流。
        </p>
      </div>
      <a-button :loading="generating" type="primary" class="rounded-lg" @click="generatePatch">
        <template #icon>
          <icon-refresh />
        </template>
        生成 Patch
      </a-button>
    </section>

    <div class="copilot-layout">
      <section class="copilot-panel">
        <div class="panel-title">
          <div>
            <h2>改图意图</h2>
            <span>描述你希望 Copilot 如何修改当前工作流。</span>
          </div>
          <a-tag color="gray">Draft</a-tag>
        </div>
        <a-textarea
          v-model="intent"
          :auto-size="{ minRows: 7, maxRows: 10 }"
          placeholder="例如：失败时重试一次、把检索和总结拆开、增加输出校验、补一个评估节点"
        />
        <div class="intent-examples">
          <button type="button" @click="intent = '把搜索和总结拆开，并增加一个评估节点'">
            拆分搜索和总结
          </button>
          <button type="button" @click="intent = '失败时重试一次，并把错误原因写入调试日志'">
            加失败重试
          </button>
          <button type="button" @click="intent = '最终输出前增加输出校验，校验通过后再发布'">
            加输出校验
          </button>
        </div>
        <div class="context-box">
          <div class="context-box__label">当前上下文范围</div>
          <ul>
            <li>当前画布摘要：Start -> Search -> LLM Summary -> End</li>
            <li>最近运行：1 次工具超时，最终输出未发布</li>
            <li>版本状态：草稿中，未生成新的 Graph 版本</li>
          </ul>
        </div>
      </section>

      <section class="copilot-panel">
        <div class="panel-title">
          <div>
            <h2>Graph Patch 预览</h2>
            <span>确认前只展示结构化变更，不写入真实工作流。</span>
          </div>
          <a-tag :color="riskMeta[riskLevel].color">{{ riskMeta[riskLevel].label }}</a-tag>
        </div>
        <div class="patch-list">
          <button
            v-for="operation in patchOperations"
            :key="operation.id"
            type="button"
            :class="['patch-item', { 'patch-item--active': activeNode === operation.target }]"
            @click="activeNode = operation.target"
          >
            <a-tag :color="operationMeta[operation.type].color">
              {{ operationMeta[operation.type].label }}
            </a-tag>
            <div class="min-w-0">
              <strong>{{ operation.summary }}</strong>
              <span>{{ operation.target }}</span>
              <p>{{ operation.detail }}</p>
            </div>
          </button>
        </div>
      </section>

      <section class="copilot-panel graph-panel">
        <div class="panel-title">
          <div>
            <h2>影响范围</h2>
            <span>{{ riskMeta[riskLevel].text }}</span>
          </div>
          <a-tag v-if="confirmed" color="green">已确认</a-tag>
        </div>
        <div class="graph-preview">
          <div class="graph-node graph-node--muted">Start</div>
          <i></i>
          <div class="graph-node">Search</div>
          <i></i>
          <div class="graph-node" :class="{ 'graph-node--active': activeNode === 'Retry Guard' }">
            Retry Guard
          </div>
          <i></i>
          <div class="graph-node">LLM Summary</div>
          <i></i>
          <div
            class="graph-node"
            :class="{ 'graph-node--active': activeNode === 'Output Validator' }"
          >
            Output Validator
          </div>
          <i></i>
          <div class="graph-node graph-node--muted">End</div>
        </div>
        <div class="impact-grid">
          <div>
            <span>下游重跑</span>
            <strong>2 个节点</strong>
          </div>
          <div>
            <span>缓存影响</span>
            <strong>Summary 缓存失效</strong>
          </div>
          <div>
            <span>外部副作用</span>
            <strong>无直接写入</strong>
          </div>
          <div>
            <span>版本记录</span>
            <strong>确认后生成</strong>
          </div>
        </div>
        <div class="confirm-bar">
          <a-button @click="confirmed = false">拒绝 Patch</a-button>
          <a-button type="primary" status="success" @click="confirmPatch">
            <template #icon>
              <icon-check />
            </template>
            确认对话式服务
          </a-button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.copilot-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: 18px;
  border: 1px solid #d7dde8;
  border-radius: 8px;
  background: linear-gradient(135deg, #ffffff 0%, #f5f7fb 100%);
  padding: 22px;
}

.copilot-header h1,
.panel-title h2 {
  margin: 0;
  color: #111827;
  letter-spacing: 0;
}

.copilot-header h1 {
  font-size: 24px;
  font-weight: 700;
}

.copilot-header p {
  margin: 8px 0 0;
  max-width: 780px;
  color: #4b5563;
  font-size: 14px;
  line-height: 1.7;
}

.copilot-layout {
  display: grid;
  grid-template-columns: minmax(280px, 0.9fr) minmax(320px, 1fr) minmax(340px, 1.1fr);
  gap: 16px;
}

.copilot-panel {
  min-width: 0;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
  padding: 18px;
}

.panel-title {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.panel-title h2 {
  font-size: 16px;
  font-weight: 700;
}

.panel-title span {
  display: block;
  margin-top: 5px;
  color: #6b7280;
  font-size: 12px;
  line-height: 1.6;
}

.intent-examples {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.intent-examples button {
  height: 30px;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  background: #fff;
  color: #374151;
  cursor: pointer;
  font-size: 12px;
  padding: 0 10px;
  transition: all 0.15s ease;
}

.intent-examples button:hover {
  border-color: #2563eb;
  color: #1d4ed8;
}

.context-box {
  margin-top: 16px;
  border-radius: 8px;
  background: #f8fafc;
  padding: 12px;
}

.context-box__label {
  margin-bottom: 8px;
  color: #111827;
  font-size: 12px;
  font-weight: 700;
}

.context-box ul {
  margin: 0;
  padding-left: 16px;
  color: #4b5563;
  font-size: 12px;
  line-height: 1.8;
}

.patch-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.patch-item {
  display: grid;
  grid-template-columns: 48px minmax(0, 1fr);
  gap: 10px;
  width: 100%;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
  cursor: pointer;
  padding: 12px;
  text-align: left;
  transition: all 0.15s ease;
}

.patch-item:hover,
.patch-item--active {
  border-color: #2563eb;
  background: #f8fbff;
}

.patch-item strong {
  display: block;
  color: #111827;
  font-size: 13px;
}

.patch-item span {
  display: block;
  margin-top: 3px;
  color: #6b7280;
  font-size: 12px;
}

.patch-item p {
  margin: 8px 0 0;
  color: #4b5563;
  font-size: 12px;
  line-height: 1.6;
}

.graph-panel {
  display: flex;
  flex-direction: column;
}

.graph-preview {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  min-height: 144px;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  background: #f8fafc;
  padding: 14px;
}

.graph-preview i {
  width: 22px;
  height: 1px;
  background: #94a3b8;
}

.graph-node {
  min-width: 92px;
  border: 1px solid #bfdbfe;
  border-radius: 8px;
  background: #eff6ff;
  color: #1e3a8a;
  font-size: 12px;
  font-weight: 700;
  line-height: 34px;
  padding: 0 10px;
  text-align: center;
}

.graph-node--muted {
  border-color: #d1d5db;
  background: #fff;
  color: #4b5563;
}

.graph-node--active {
  border-color: #f97316;
  background: #fff7ed;
  color: #9a3412;
}

.impact-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.impact-grid div {
  border-radius: 8px;
  background: #f9fafb;
  padding: 12px;
}

.impact-grid span {
  display: block;
  color: #6b7280;
  font-size: 12px;
}

.impact-grid strong {
  display: block;
  margin-top: 5px;
  color: #111827;
  font-size: 13px;
}

.confirm-bar {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: auto;
  padding-top: 16px;
}

@media (max-width: 1180px) {
  .copilot-layout {
    grid-template-columns: 1fr;
  }
}
</style>
