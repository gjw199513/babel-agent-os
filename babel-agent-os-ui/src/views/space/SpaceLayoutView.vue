<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const createType = ref<string>('')

const pageMeta = computed(() => {
  const path = route.path

  if (path.startsWith('/space/chat-services') || path.startsWith('/space/chat-services')) {
    return {
      title: t('space.chatServices'),
      description: t('space.chatServicesDescription'),
      icon: 'icon-message',
      group: t('nav.services'),
    }
  }
  if (path.startsWith('/space/structured-services')) {
    return {
      title: t('space.structuredServices'),
      description: t('space.structuredServicesDescription'),
      icon: 'icon-chat-service',
      group: t('nav.services'),
    }
  }
  if (path.startsWith('/space/workflows/spec-to-graph')) {
    return {
      title: t('space.specToGraph'),
      description: t('space.specToGraphDescription'),
      icon: 'icon-file',
      group: t('nav.orchestration'),
    }
  }
  if (path.startsWith('/space/workflows/graph-copilot')) {
    return {
      title: 'Graph Copilot',
      description: t('space.graphCopilotDescription'),
      icon: 'icon-mind-mapping',
      group: t('nav.orchestration'),
    }
  }
  if (path.startsWith('/space/agent-orchestration') || path.startsWith('/space/workflows/multi-agent')) {
    return {
      title: t('space.agentOrchestration'),
      description: t('space.agentOrchestrationDescription'),
      icon: 'icon-mind-mapping',
      group: t('nav.orchestration'),
    }
  }
  if (path.startsWith('/space/workflows')) {
    return {
      title: t('space.workflows'),
      description: t('space.workflowsDescription'),
      icon: 'icon-branch',
      group: t('nav.orchestration'),
    }
  }
  if (path.startsWith('/space/tools')) {
    return {
      title: t('space.tools'),
      description: t('space.toolsDescription'),
      icon: 'icon-tool',
      group: t('nav.assets'),
    }
  }
  if (path.startsWith('/space/datasets')) {
    return {
      title: t('space.datasets'),
      description: t('space.datasetsDescription'),
      icon: 'icon-storage',
      group: t('nav.assets'),
    }
  }
  if (path.startsWith('/space/data-assets')) {
    return {
      title: t('space.dataAssets'),
      description: t('space.dataAssetsDescription'),
      icon: 'icon-storage',
      group: t('nav.assets'),
    }
  }
  if (path.startsWith('/space/templates-solutions') || path.startsWith('/space/assets')) {
    return {
      title: t('space.templatesSolutions'),
      description: t('space.templatesSolutionsDescription'),
      icon: 'icon-file',
      group: t('nav.assets'),
    }
  }

  return {
    title: t('space.title'),
    description: '',
    icon: 'icon-user',
    group: '',
  }
})

const isSpecToGraphRoute = computed(() => route.path.startsWith('/space/workflows/spec-to-graph'))
const isMultiAgentRoute = computed(
  () => route.path.startsWith('/space/agent-orchestration') || route.path.startsWith('/space/workflows/multi-agent'),
)

</script>

<template>
  <div class="workbench-list-layout">
    <div class="workbench-list-layout__header">
      <WorkbenchListHeader
        :title="pageMeta.title"
        :description="pageMeta.description"
        :eyebrow="pageMeta.group"
        :icon="pageMeta.icon"
      >
        <template #actions>
        <a-button v-if="route.path.startsWith('/space/chat-services') || route.path.startsWith('/space/chat-services')" type="primary" class="rounded-lg"
          @click="createType = 'app'">
          {{ t('space.createChatService') }}
        </a-button>
        <a-space v-if="route.path.startsWith('/space/tools')">
          <a-dropdown
            trigger="click"
            @select="(value) => (createType = String(value))"
          >
            <a-button type="primary" class="rounded-lg">
              {{ t('space.createTool') }}
              <template #icon>
                <icon-down />
              </template>
            </a-button>
            <template #content>
              <a-doption value="tool">{{ t('space.createOpenApiTool') }}</a-doption>
              <a-doption value="mcp_tool">{{ t('space.addMcpServer') }}</a-doption>
              <a-doption value="cli_tool">{{ t('space.addCliTool') }}</a-doption>
            </template>
          </a-dropdown>
        </a-space>
        <a-button v-if="isMultiAgentRoute" type="primary" class="rounded-lg"
          @click="router.push({ name: 'store-multi-agent-list' })">
          从模板创建
        </a-button>
        <a-space v-if="route.path.startsWith('/space/workflows') && !isMultiAgentRoute">
          <a-dropdown trigger="click" @select="(value) => {
            if (value === 'blank') createType = 'workflow'
            if (value === 'spec') {
              if (route.path.startsWith('/space/workflows/spec-to-graph')) {
                router.push({ name: 'space-workflows-list', query: { create_type: 'code_project' } })
              } else {
                createType = 'code_project'
              }
            }
          }">
            <a-button type="primary" class="rounded-lg">
              {{ t('space.createWorkflow') }}
              <template #icon>
                <icon-down />
              </template>
            </a-button>
            <template #content>
              <a-doption value="blank">{{ t('space.createBlankWorkflow') }}</a-doption>
              <a-doption value="spec">{{ t('space.createWorkflowFromSpec') }}</a-doption>
            </template>
          </a-dropdown>
        </a-space>
        <a-button v-if="route.path.startsWith('/space/structured-services')" type="primary" class="rounded-lg"
          @click="createType = 'assistant'">
          {{ t('space.createStructuredService') }}
        </a-button>
        <a-button v-if="route.path.startsWith('/space/datasets')" type="primary" class="rounded-lg"
          @click="createType = 'dataset'">
          {{ t('space.createDataset') }}
        </a-button>
        </template>
      </WorkbenchListHeader>
    </div>
    <div :class="['workbench-list-layout__content', 'space-page-content', { 'space-page-content--scrollable': isSpecToGraphRoute }]">
      <router-view v-slot="{ Component }">
        <component
          :is="Component"
          :key="route.fullPath"
          :create-type="createType"
          @update:create-type="createType = $event"
        />
      </router-view>
    </div>
  </div>
</template>

<style scoped>
.space-page-content {
  min-height: 0;
}

.space-page-content--scrollable {
  flex: 1 1 auto;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

</style>
