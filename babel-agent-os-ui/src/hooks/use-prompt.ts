import { ref } from 'vue'
import type { CommitPromptVersionRequest, Prompt, PromptDiff, PromptRequest, PromptVersion } from '@/models/prompt'
import {
  archivePrompt,
  commitPromptVersion,
  createPrompt,
  getPrompt,
  getPromptDiff,
  getPrompts,
  getPromptVersions,
  savePromptDraft,
  setDefaultPromptVersion,
  updatePrompt,
} from '@/services/prompt'

export const usePrompts = () => {
  const loading = ref(false)
  const prompts = ref<Prompt[]>([])

  const loadPrompts = async (params: { search_word?: string; status?: string } = {}) => {
    loading.value = true
    try {
      const resp = await getPrompts({ current_page: 1, page_size: 50, ...params })
      prompts.value = resp.data.list
    } finally {
      loading.value = false
    }
  }

  return { loading, prompts, loadPrompts }
}

export const usePromptDetail = () => {
  const loading = ref(false)
  const prompt = ref<Prompt | null>(null)
  const versions = ref<PromptVersion[]>([])

  const loadPrompt = async (promptId: string) => {
    loading.value = true
    try {
      const [promptResp, versionResp] = await Promise.all([
        getPrompt(promptId),
        getPromptVersions(promptId),
      ])
      prompt.value = promptResp.data
      versions.value = versionResp.data
      return prompt.value
    } finally {
      loading.value = false
    }
  }

  return { loading, prompt, versions, loadPrompt }
}

export const useSavePrompt = () => {
  const loading = ref(false)

  const handleSavePrompt = async (promptId: string, payload: PromptRequest) => {
    loading.value = true
    try {
      const resp = promptId ? await updatePrompt(promptId, payload) : await createPrompt(payload)
      return resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, handleSavePrompt }
}

export const usePromptActions = () => {
  const loading = ref(false)

  const handleSaveDraft = async (promptId: string, content: string) => {
    loading.value = true
    try {
      const resp = await savePromptDraft(promptId, content)
      return resp.data
    } finally {
      loading.value = false
    }
  }

  const handleCommitVersion = async (promptId: string, payload: CommitPromptVersionRequest) => {
    loading.value = true
    try {
      const resp = await commitPromptVersion(promptId, payload)
      return resp.data
    } finally {
      loading.value = false
    }
  }

  const handleSetDefaultVersion = async (promptId: string, versionId: string) => {
    loading.value = true
    try {
      const resp = await setDefaultPromptVersion(promptId, versionId)
      return resp.data
    } finally {
      loading.value = false
    }
  }

  const handleArchivePrompt = async (promptId: string) => {
    loading.value = true
    try {
      await archivePrompt(promptId)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleSaveDraft, handleCommitVersion, handleSetDefaultVersion, handleArchivePrompt }
}

export const usePromptDiff = () => {
  const loading = ref(false)
  const diff = ref<PromptDiff | null>(null)

  const loadDiff = async (promptId: string, fromVersionId: string, toVersionId: string) => {
    loading.value = true
    try {
      const resp = await getPromptDiff(promptId, fromVersionId, toVersionId)
      diff.value = resp.data
      return diff.value
    } finally {
      loading.value = false
    }
  }

  return { loading, diff, loadDiff }
}
