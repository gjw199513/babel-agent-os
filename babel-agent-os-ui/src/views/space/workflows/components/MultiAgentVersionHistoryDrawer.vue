<script setup lang="ts">
import moment from 'moment/moment'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message, Modal } from '@arco-design/web-vue'
import {
  getMultiAgentGraphVersion,
  getMultiAgentGraphVersions,
  rollbackMultiAgentGraphVersion,
} from '@/services/workflow'
import type { MultiAgentGraphVersion } from '@/models/workflow'

const props = defineProps<{
  visible: boolean
  orchestrationId: string
  mode: string
  initialVersionId?: string
}>()

const emit = defineEmits<{
  'update:visible': [visible: boolean]
  'restored': [version: MultiAgentGraphVersion]
}>()

const { t } = useI18n()
const loadingVersions = ref(false)
const loadingDetail = ref(false)
const restoring = ref(false)
const versions = ref<MultiAgentGraphVersion[]>([])
const selectedVersion = ref<MultiAgentGraphVersion | null>(null)

const currentVersionId = computed(() => versions.value[0]?.id || '')
const selectedGraph = computed(() => selectedVersion.value?.graph || {})
const selectedNodes = computed<Record<string, any>[]>(() => selectedGraph.value.nodes || [])
const selectedEdges = computed<Record<string, any>[]>(() => selectedGraph.value.edges || [])
const selectedAgents = computed(() => selectedNodes.value.filter((node) => node.node_type === 'agent'))
const nodeTitleById = computed(() => new Map(
  selectedNodes.value.map((node) => [String(node.id), String(node.title || node.id)]),
))

const formatTime = (timestamp?: number) => {
  if (!timestamp) return '-'
  return moment(timestamp * 1000).format('YYYY-MM-DD HH:mm:ss')
}

const sourceLabel = (source: string) => {
  if (source === 'rollback') return t('multiAgent.versionSourceRollback')
  if (source === 'manual_edit') return t('multiAgent.versionSourceManual')
  return source || t('multiAgent.versionSourceUnknown')
}

const selectVersion = async (version: MultiAgentGraphVersion) => {
  if (version.graph) {
    selectedVersion.value = version
    return
  }
  try {
    loadingDetail.value = true
    const resp = await getMultiAgentGraphVersion(props.orchestrationId, version.id)
    selectedVersion.value = resp.data
  } finally {
    loadingDetail.value = false
  }
}

const loadVersions = async () => {
  if (!props.orchestrationId) return
  try {
    loadingVersions.value = true
    const loadedVersions: MultiAgentGraphVersion[] = []
    let currentPage = 1
    let totalPage = 1
    do {
      const resp = await getMultiAgentGraphVersions(props.orchestrationId, {
        current_page: currentPage,
        page_size: 50,
      })
      loadedVersions.push(...resp.data.list)
      totalPage = resp.data.paginator.total_page
      currentPage += 1
    } while (currentPage <= totalPage)
    versions.value = loadedVersions
    const initial = versions.value.find((version) => version.id === props.initialVersionId)
      || versions.value[0]
    selectedVersion.value = null
    if (initial) await selectVersion(initial)
  } finally {
    loadingVersions.value = false
  }
}

const restoreSelectedVersion = () => {
  const target = selectedVersion.value
  if (!target || target.id === currentVersionId.value) return
  Modal.warning({
    title: t('multiAgent.restoreVersionTitle', { version: target.version_number }),
    content: t('multiAgent.restoreVersionContent', { version: target.version_number }),
    okText: t('multiAgent.restoreVersionAction'),
    cancelText: t('common.cancel'),
    hideCancel: false,
    onOk: async () => {
      try {
        restoring.value = true
        const resp = await rollbackMultiAgentGraphVersion(props.orchestrationId, target.id)
        Message.success(t('multiAgent.restoreVersionSuccess', {
          version: target.version_number,
          current: resp.data.version_number,
        }))
        emit('restored', resp.data)
        await loadVersions()
      } finally {
        restoring.value = false
      }
    },
  })
}

watch(
  () => props.visible,
  (visible) => {
    if (visible) void loadVersions()
  },
)
</script>

<template>
  <a-drawer
    :visible="visible"
    :title="t('multiAgent.versionHistory')"
    :width="860"
    :footer="false"
    unmount-on-close
    @update:visible="emit('update:visible', $event)"
  >
    <div class="version-history-shell">
      <aside class="version-history-list">
        <div class="version-history-list__header">
          <div>
            <div class="version-history-list__title">{{ t('multiAgent.versionTimeline') }}</div>
            <div class="version-history-list__count">
              {{ t('multiAgent.versionCount', { count: versions.length }) }}
            </div>
          </div>
          <a-button size="mini" type="text" :loading="loadingVersions" @click="loadVersions">
            <template #icon><icon-refresh /></template>
          </a-button>
        </div>

        <a-spin :loading="loadingVersions">
          <a-empty v-if="versions.length === 0" :description="t('multiAgent.noVersions')" />
          <div v-else class="version-timeline">
            <button
              v-for="version in versions"
              :key="version.id"
              type="button"
              class="version-timeline__item"
              :class="{ 'is-active': selectedVersion?.id === version.id }"
              @click="selectVersion(version)"
            >
              <span class="version-timeline__rail">
                <span class="version-timeline__dot" />
              </span>
              <span class="version-timeline__body">
                <span class="version-timeline__topline">
                  <strong>v{{ version.version_number }}</strong>
                  <a-tag v-if="version.id === currentVersionId" size="small" color="green">
                    {{ t('multiAgent.currentVersion') }}
                  </a-tag>
                  <a-tag v-else-if="version.source === 'rollback'" size="small" color="orange">
                    {{ sourceLabel(version.source) }}
                  </a-tag>
                </span>
                <span class="version-timeline__message">
                  {{ version.commit_message || sourceLabel(version.source) }}
                </span>
                <span class="version-timeline__time">{{ formatTime(version.created_at) }}</span>
              </span>
            </button>
          </div>
        </a-spin>
      </aside>

      <main class="version-detail">
        <a-spin :loading="loadingDetail">
          <a-empty v-if="!selectedVersion" :description="t('multiAgent.selectVersion')" />
          <template v-else>
            <header class="version-detail__header">
              <div>
                <div class="version-detail__eyebrow">
                  {{ t('multiAgent.versionSnapshot') }} · {{ sourceLabel(selectedVersion.source) }}
                </div>
                <div class="version-detail__title">v{{ selectedVersion.version_number }}</div>
                <div class="version-detail__time">{{ formatTime(selectedVersion.created_at) }}</div>
              </div>
              <a-button
                type="primary"
                status="warning"
                :loading="restoring"
                :disabled="selectedVersion.id === currentVersionId"
                @click="restoreSelectedVersion"
              >
                <template #icon><icon-undo /></template>
                {{ selectedVersion.id === currentVersionId
                  ? t('multiAgent.currentVersion')
                  : t('multiAgent.restoreVersionAction')
                }}
              </a-button>
            </header>

            <div class="version-stat-grid">
              <div class="version-stat">
                <span>{{ t('multiAgent.versionAgents') }}</span>
                <strong>{{ selectedAgents.length }}</strong>
              </div>
              <div class="version-stat">
                <span>{{ t('multiAgent.versionRelations') }}</span>
                <strong>{{ selectedEdges.length }}</strong>
              </div>
              <div class="version-stat">
                <span>{{ t('multiAgent.versionMode') }}</span>
                <strong>{{ mode }}</strong>
              </div>
            </div>

            <section class="version-detail__section">
              <div class="version-detail__section-title">{{ t('multiAgent.versionChanges') }}</div>
              <div v-if="selectedVersion.change_summary.length" class="version-change-list">
                <div v-for="change in selectedVersion.change_summary" :key="change" class="version-change">
                  <span />
                  {{ change }}
                </div>
              </div>
              <div v-else class="version-detail__empty">{{ t('multiAgent.noVersionChanges') }}</div>
            </section>

            <section class="version-detail__section">
              <div class="version-detail__section-title">{{ t('multiAgent.versionAgentBindings') }}</div>
              <div class="version-agent-list">
                <div v-for="agent in selectedAgents" :key="agent.id" class="version-agent">
                  <div class="version-agent__identity">
                    <span class="version-agent__icon"><icon-robot /></span>
                    <span>
                      <strong>{{ agent.title }}</strong>
                      <small>{{ agent.agent_role || agent.agent_kind || 'Agent' }}</small>
                    </span>
                  </div>
                  <div class="version-agent__binding">
                    <a-tag size="small" :color="agent.chat_service_id ? 'green' : 'gray'">
                      {{ agent.chat_service_id
                        ? t('multiAgent.boundChatService')
                        : t('multiAgent.unboundChatService')
                      }}
                    </a-tag>
                    <span>{{ agent.chat_service_name || '-' }}</span>
                  </div>
                </div>
              </div>
            </section>

            <section class="version-detail__section">
              <div class="version-detail__section-title">{{ t('multiAgent.versionRelations') }}</div>
              <div v-if="selectedEdges.length" class="version-relation-list">
                <div v-for="edge in selectedEdges" :key="edge.id" class="version-relation">
                  <span>{{ nodeTitleById.get(String(edge.source)) || edge.source }}</span>
                  <icon-arrow-right />
                  <span>{{ nodeTitleById.get(String(edge.target)) || edge.target }}</span>
                </div>
              </div>
              <div v-else class="version-detail__empty">{{ t('multiAgent.noVersionRelations') }}</div>
            </section>
          </template>
        </a-spin>
      </main>
    </div>
  </a-drawer>
</template>

<style scoped>
.version-history-shell {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  min-height: calc(100vh - 112px);
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 16px;
  background: var(--color-bg-1);
}

.version-history-list {
  min-width: 0;
  border-right: 1px solid var(--color-border-2);
  background: var(--color-fill-1);
}

.version-history-list__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px;
  border-bottom: 1px solid var(--color-border-2);
}

.version-history-list__title,
.version-detail__section-title {
  color: var(--color-text-1);
  font-size: 14px;
  font-weight: 650;
}

.version-history-list__count,
.version-detail__time {
  margin-top: 3px;
  color: var(--color-text-3);
  font-size: 12px;
}

.version-timeline {
  padding: 10px;
}

.version-timeline__item {
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr);
  width: 100%;
  border: 1px solid transparent;
  border-radius: 12px;
  padding: 10px 10px 10px 6px;
  color: var(--color-text-1);
  text-align: left;
  transition: border-color 160ms ease, background-color 160ms ease;
}

.version-timeline__item:hover,
.version-timeline__item.is-active {
  border-color: rgb(var(--primary-3));
  background: rgb(var(--primary-1));
}

.version-timeline__rail {
  position: relative;
  display: flex;
  justify-content: center;
}

.version-timeline__rail::after {
  position: absolute;
  top: 14px;
  bottom: -18px;
  width: 1px;
  background: var(--color-border-3);
  content: '';
}

.version-timeline__item:last-child .version-timeline__rail::after {
  display: none;
}

.version-timeline__dot {
  z-index: 1;
  width: 8px;
  height: 8px;
  margin-top: 5px;
  border: 2px solid var(--color-bg-1);
  border-radius: 50%;
  background: rgb(var(--primary-6));
  box-shadow: 0 0 0 2px rgb(var(--primary-2));
}

.version-timeline__body,
.version-timeline__topline {
  display: flex;
  min-width: 0;
}

.version-timeline__body {
  flex-direction: column;
  gap: 4px;
}

.version-timeline__topline {
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.version-timeline__message {
  overflow: hidden;
  color: var(--color-text-2);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.version-timeline__time {
  color: var(--color-text-3);
  font-size: 11px;
}

.version-detail {
  min-width: 0;
  overflow: auto;
  padding: 24px;
}

.version-detail__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
}

.version-detail__eyebrow {
  color: rgb(var(--primary-6));
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.version-detail__title {
  margin-top: 4px;
  color: var(--color-text-1);
  font-size: 30px;
  font-weight: 720;
  letter-spacing: -0.03em;
}

.version-stat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 22px;
}

.version-stat {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  padding: 14px;
  background: var(--color-fill-1);
}

.version-stat span {
  color: var(--color-text-3);
  font-size: 11px;
}

.version-stat strong {
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 18px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.version-detail__section {
  margin-top: 24px;
}

.version-change-list,
.version-agent-list,
.version-relation-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.version-change,
.version-agent,
.version-relation {
  border: 1px solid var(--color-border-2);
  border-radius: 10px;
  background: var(--color-bg-1);
}

.version-change {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px;
  color: var(--color-text-2);
  font-size: 12px;
}

.version-change > span {
  width: 6px;
  height: 6px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: rgb(var(--primary-6));
}

.version-agent {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 12px;
}

.version-agent__identity,
.version-agent__binding {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 9px;
}

.version-agent__icon {
  display: grid;
  width: 30px;
  height: 30px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 9px;
  color: rgb(var(--primary-6));
  background: rgb(var(--primary-1));
}

.version-agent__identity strong,
.version-agent__identity small {
  display: block;
}

.version-agent__identity strong {
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.version-agent__identity small,
.version-agent__binding > span {
  color: var(--color-text-3);
  font-size: 11px;
}

.version-relation {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  color: var(--color-text-2);
  font-size: 12px;
}

.version-relation svg {
  color: rgb(var(--primary-6));
}

.version-detail__empty {
  margin-top: 10px;
  border-radius: 10px;
  padding: 18px;
  color: var(--color-text-3);
  background: var(--color-fill-1);
  font-size: 12px;
  text-align: center;
}

@media (max-width: 760px) {
  .version-history-shell {
    grid-template-columns: 1fr;
  }

  .version-history-list {
    max-height: 260px;
    overflow: auto;
    border-right: 0;
    border-bottom: 1px solid var(--color-border-2);
  }

  .version-stat-grid {
    grid-template-columns: 1fr;
  }
}
</style>
