import { createRouter, createWebHistory } from 'vue-router'
import auth from '@/utils/auth'
import DefaultLayout from '@/views/layouts/DefaultLayout.vue'
import BlankLayout from '@/views/layouts/BlankLayout.vue'
import { usePreferenceStore } from '@/stores/preference'
import { useRuntimeStore } from '@/stores/runtime'
import { useCredentialStore } from '@/stores/credential'
import { useAccountStore } from '@/stores/account'
import { getCurrentUser } from '@/services/account'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: DefaultLayout,
      children: [
        {
          path: '',
          redirect: 'home',
        },
        {
          path: 'home',
          name: 'pages-home',
          component: () => import('@/views/pages/HomeView.vue'),
        },
        {
          path: 'home/projects/:project_id',
          name: 'pages-home-project-detail',
          component: () => import('@/views/pages/ProjectDetailView.vue'),
        },
        {
          path: 'mermaid-test',
          name: 'mermaid-test',
          component: () => import('@/components/MermaidTest.vue'),
          meta: {
            title: 'Mermaid 测试',
          },
        },
        {
          path: 'space',
          name: 'space',
          component: () => import('@/views/space/SpaceLayoutView.vue'),
          redirect: '/space/chat-services',
          meta: {
            title: '我的空间',
          },
          children: [
            {
              path: 'chat-services',
              name: 'space-chat-services-list',
              component: () => import('@/views/space/chat-services/ListView.vue'),
            },
            {
              path: 'tools',
              name: 'space-tools-list',
              component: () => import('@/views/space/tools/ListView.vue'),
            },
            {
              path: 'workflows/spec-to-graph',
              name: 'space-workflows-spec-to-graph',
              component: () => import('@/views/space/workflows/CodeFirstProjectView.vue'),
            },
            {
              path: 'workflows/multi-agent',
              alias: 'agent-orchestration',
              name: 'space-workflows-multi-agent',
              component: () => import('@/views/space/workflows/MultiAgentTemplatesView.vue'),
            },
            {
              path: 'workflows/graph-copilot',
              name: 'space-workflows-graph-copilot',
              component: () => import('@/views/space/workflows/GraphCopilotView.vue'),
            },
            {
              path: 'workflows',
              name: 'space-workflows-list',
              component: () => import('@/views/space/workflows/ListView.vue'),
            },
            {
              path: 'assets',
              alias: 'templates-solutions',
              name: 'space-assets-list',
              component: () => import('@/views/space/assets/ListView.vue'),
            },
            {
              path: 'datasets',
              name: 'space-datasets-list',
              component: () => import('@/views/space/datasets/ListView.vue'),
            },
            {
              path: 'data-assets',
              name: 'space-data-assets-list',
              component: () => import('@/views/space/data-assets/ListView.vue'),
            },
            {
              path: 'structured-services',
              name: 'space-structuredServices-list',
              component: () => import('@/views/space/structured-services/ListView.vue'),
            },
          ],
        },
        {
          path: 'space/datasets/:dataset_id/documents',
          name: 'space-datasets-documents-list',
          component: () => import('@/views/space/datasets/documents/ListView.vue'),
        },
        {
          path: 'space/datasets/:dataset_id/documents/create',
          name: 'space-datasets-documents-create',
          component: () => import('@/views/space/datasets/documents/CreateView.vue'),
        },
        {
          path: 'space/datasets/:dataset_id/documents/:document_id/segments',
          name: 'space-datasets-documents-segments-list',
          component: () => import('@/views/space/datasets/documents/segments/ListView.vue'),
        },
        {
          path: 'store/chat-services',
          name: 'store-chat-services-list',
          component: () => import('@/views/store/chat-services/ListView.vue'),
        },
        {
          path: 'store/tools',
          name: 'store-tools-list',
          component: () => import('@/views/store/tools/ListView.vue'),
        },
        {
          path: 'store/workflows',
          name: 'store-workflows-list',
          component: () => import('@/views/store/workflows/ListView.vue'),
        },
        {
          path: 'store/multi-agent',
          name: 'store-multi-agent-list',
          component: () => import('@/views/store/multi-agent/ListView.vue'),
        },
        {
          path: 'openapi',
          component: () => import('@/views/openapi/OpenAPILayoutView.vue'),
          children: [
            {
              path: '',
              name: 'openapi-index',
              component: () => import('@/views/openapi/IndexView.vue'),
            },
            {
              path: 'api-keys',
              name: 'openapi-api-keys-list',
              component: () => import('@/views/openapi/api-keys/ListView.vue'),
            },
          ],
        },
        {
          path: 'runtime-configs',
          name: 'runtime-configs-list',
          component: () => import('@/views/runtime-configs/ListView.vue'),
        },
        {
          path: 'packages/redeem',
          name: 'official-packages-redeem',
          component: () => import('@/views/official-packages/RedeemView.vue'),
        },
        {
          path: 'prompts',
          name: 'prompts-list',
          component: () => import('@/views/prompts/ListView.vue'),
        },
        {
          path: 'prompts/:prompt_id',
          name: 'prompts-detail',
          component: () => import('@/views/prompts/ListView.vue'),
        },
        {
          path: 'skills',
          name: 'skills-list',
          component: () => import('@/views/skills/ListView.vue'),
        },
        {
          path: 'skills/:skill_id',
          name: 'skills-detail',
          component: () => import('@/views/skills/ListView.vue'),
        },
      ],
    },
    {
      path: '/',
      component: BlankLayout,
      children: [
        {
          path: 'auth/login',
          name: 'auth-login',
          component: () => import('@/views/auth/LoginView.vue'),
        },
        {
          path: 'auth/register',
          name: 'auth-register',
          component: () => import('@/views/auth/RegisterView.vue'),
        },
        {
          path: 'auth/authorize/:provider_name',
          name: 'auth-authorize',
          component: () => import('@/views/auth/AuthorizeView.vue'),
        },
        {
          path: 'space/chat-services',
          component: () => import('@/views/space/chat-services/ChatServiceLayoutView.vue'),
          children: [
            {
              path: ':chat_service_id',
              name: 'space-chat-services-detail',
              component: () => import('@/views/space/chat-services/DetailView.vue'),
            },
            {
              path: ':chat_service_id/published',
              name: 'space-chat-services-published',
              component: () => import('@/views/space/chat-services/PublishedView.vue'),
            },
            {
              path: ':chat_service_id/analysis',
              name: 'space-chat-services-analysis',
              component: () => import('@/views/space/chat-services/AnalysisView.vue'),
            },
          ],
        },
        {
          path: 'space/workflows/:workflow_id',
          name: 'space-workflows-detail',
          component: () => import('@/views/space/workflows/DetailView.vue'),
        },
        {
          path: 'space/agent-orchestration/:orchestration_id',
          name: 'space-agent-orchestration-detail',
          component: () => import('@/views/space/workflows/MultiAgentDetailView.vue'),
        },
        {
          path: 'space/data-assets/:asset_id',
          name: 'space-data-assets-detail',
          component: () => import('@/views/space/data-assets/ListView.vue'),
        },
        {
          path: 'space/assets/:asset_id',
          name: 'space-assets-detail',
          component: () => import('@/views/space/assets/DetailView.vue'),
        },
        {
          path: 'space/structured-services',
          component: () => import('@/views/space/structured-services/StructuredServiceLayoutView.vue'),
          children: [
            {
              path: ':structured_service_id',
              name: 'space-structuredServices-detail',
              component: () => import('@/views/space/structured-services/DetailView.vue'),
            },
            {
              path: ':structured_service_id/published',
              name: 'space-structuredServices-published',
              component: () => import('@/views/space/structured-services/PublishedView.vue'),
            },
            {
              path: ':structured_service_id/analysis',
              name: 'space-structuredServices-analysis',
              component: () => import('@/views/space/structured-services/AnalysisView.vue'),
            },
          ],
        },
        {
          path: 'web-chat-services/:token',
          name: 'web-chat-services-index',
          component: () => import('@/views/web-chat-services/IndexView.vue'),
        },
        {
          path: '/errors/404',
          name: 'errors-not-found',
          component: () => import('@/views/errors/NotFoundView.vue'),
        },
        {
          path: '/errors/403',
          name: 'errors-forbidden',
          component: () => import('@/views/errors/ForbiddenView.vue'),
        },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const preferenceStore = usePreferenceStore()
  const runtimeStore = useRuntimeStore()
  const credentialStore = useCredentialStore()
  const accountStore = useAccountStore()
  const bootstrapStatus = await runtimeStore.loadBootstrapStatus()
  preferenceStore.setRuntimeProfile(bootstrapStatus.profile)

  if (auth.isLogin() && bootstrapStatus.local && bootstrapStatus.registration_locked) {
    try {
      if (!accountStore.account.id) {
        const resp = await getCurrentUser()
        accountStore.update(resp.data)
      }
      const registeredAccountId = bootstrapStatus.registered_account?.id
      if (registeredAccountId && accountStore.account.id && accountStore.account.id !== registeredAccountId) {
        credentialStore.clear()
        accountStore.clear()
        return { name: 'auth-login' }
      }
    } catch {
      credentialStore.clear()
      accountStore.clear()
      return { name: 'auth-login' }
    }
  }

  if (to.name === 'auth-register' && !runtimeStore.canRegister) {
    return { name: 'auth-login' }
  }

  // Local installations start with the one-time administrator registration.
  // Once the account exists, the runtime lock makes the login page the only
  // available authentication entry point.
  if (
    to.name === 'auth-login' &&
    bootstrapStatus.local &&
    bootstrapStatus.registration_available
  ) {
    return { name: 'auth-register' }
  }

  if (
    !auth.isLogin() &&
    ![
      'auth-login',
      'auth-authorize',
      'web-chat-services-index',
      ...(runtimeStore.canRegister ? ['auth-register'] : []),
    ].includes(to.name as string)
  ) {
    return { path: '/auth/login' }
  }
})

export default router
