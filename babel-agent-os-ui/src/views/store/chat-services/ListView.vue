<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  useAddBuiltinChatServiceToSpace,
  useGetBuiltinChatServiceCategories,
  useGetBuiltinChatServices,
} from '@/hooks/use-builtin-chat-service'
import moment from 'moment/moment'

// 1.定义页面所需数据
const { t } = useI18n()
const category = ref('all')
const search_word = ref('')
const { categories, loadBuiltinChatServiceCategories } = useGetBuiltinChatServiceCategories()
const { loading: getBuiltinChatServicesLoading, chatServices, loadBuiltinChatServices } = useGetBuiltinChatServices()
const { handleAddBuiltinChatServiceToSpace } = useAddBuiltinChatServiceToSpace()
const filterChatServices = computed(() => {
  return chatServices.value.filter((item) => {
    // 分别检索分类信息+搜索词，只有同时符合的时候才返回数据
    const matchCategory = category.value === 'all' || item.category === category.value
    const matchSearchWord =
      search_word.value === '' || item.name.toLowerCase().includes(search_word.value)

    return matchCategory && matchSearchWord
  })
})

onMounted(() => {
  loadBuiltinChatServiceCategories()
  loadBuiltinChatServices()
})
</script>

<template>
  <a-spin :loading="getBuiltinChatServicesLoading" class="block h-full w-full">
    <div class="p-6 flex flex-col">
      <!-- 顶层标题 -->
      <div class="flex items-center justify-between mb-6">
        <!-- 左侧标题 -->
        <div class="flex items-center gap-2">
          <a-avatar :size="32" class="bg-blue-700">
            <icon-common :size="18" />
          </a-avatar>
          <div class="text-lg font-medium text-gray-900">{{ t('store.appStore') }}</div>
        </div>
      </div>
      <!-- 对话式服务分类+搜索框 -->
      <div class="flex items-center justify-between mb-6">
        <!-- 左侧分类 -->
        <div class="flex items-center gap-2">
          <a-button
            :type="category === 'all' ? 'secondary' : 'text'"
            class="rounded-lg !text-gray-700 px-3"
            @click="category = 'all'"
          >
            {{ t('common.all') }}
          </a-button>
          <a-button
            v-for="item in categories"
            :key="item.category"
            :type="category === item.category ? 'secondary' : 'text'"
            class="rounded-lg !text-gray-700 px-3"
            @click="category = item.category"
          >
            {{ item.name }}
          </a-button>
        </div>
        <!-- 右侧搜索 -->
        <a-input-search
          v-model="search_word"
          :placeholder="t('store.searchChatService')"
          class="w-[240px] bg-white rounded-lg border-gray-300"
          @press-enter="(event: KeyboardEvent) => (search_word = (event.target as HTMLInputElement).value)"
        />
      </div>
      <!-- 底部对话式服务列表 -->
      <a-row :gutter="[20, 20]" class="flex-1">
        <!-- 有数据的UI状态 -->
        <a-col v-for="app in filterChatServices" :key="app.id" :span="6">
          <a-card hoverable class="cursor-pointer rounded-lg">
            <!-- 顶部对话式服务名称 -->
            <div class="flex items-center gap-3 mb-3">
              <!-- 左侧图标 -->
              <a-avatar :size="40" shape="square" :image-url="app.icon" />
              <!-- 右侧ChatService信息 -->
              <div class="flex flex-1 justify-between">
                <div class="flex flex-col">
                  <div class="text-base text-gray-900 font-bold">{{ app.name }}</div>
                  <div class="text-xs text-gray-500 line-clamp-1">
                    {{ app.model_config.provider }} · {{ app.model_config.model }}
                  </div>
                </div>
                <!-- 操作按钮 -->
                <a-dropdown position="br">
                  <a-button type="text" size="small" class="rounded-lg !text-gray-700">
                    <template #icon>
                      <icon-more />
                    </template>
                  </a-button>
                  <template #content>
                    <a-doption @click="async () => await handleAddBuiltinChatServiceToSpace(app.id)">
                      {{ t('store.addToWorkspace') }}
                    </a-doption>
                  </template>
                </a-dropdown>
              </div>
            </div>
            <!-- ChatService的描述信息 -->
            <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
              {{ app.description }}
            </div>
            <!-- 对话式服务的归属者信息 -->
            <div class="flex items-center gap-1.5">
              <a-avatar :size="18" class="bg-blue-700">
                <icon-user />
              </a-avatar>
              <div class="text-xs text-gray-400">
                {{ t('common.productName') }} · {{ t('store.publishedAt') }}
                {{ moment(app.created_at * 1000).format('MM-DD HH:mm') }}
              </div>
            </div>
          </a-card>
        </a-col>
        <!-- 没数据的UI状态 -->
        <a-col v-if="filterChatServices.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyChatServices')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
      </a-row>
    </div>
  </a-spin>
</template>

<style scoped></style>
