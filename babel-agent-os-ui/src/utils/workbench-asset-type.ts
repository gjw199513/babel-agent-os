type Translate = (key: string) => string

const ASSET_TYPE_LABEL_KEYS: Record<string, string> = {
  api_tool: 'space.tools',
  chat_service: 'space.chatServices',
  data_asset: 'space.dataAssets',
  dataset: 'space.datasets',
  mcp_tool: 'space.tools',
  multi_agent: 'space.agentOrchestration',
  prompt: 'nav.promptManager',
  skill: 'nav.skillManager',
  solution_asset: 'space.templatesSolutions',
  solution_manifest: 'space.templatesSolutions',
  solution: 'space.templatesSolutions',
  structured_service: 'space.structuredServices',
  tool: 'space.tools',
  tool_provider: 'space.tools',
  workflow: 'space.workflows',
}

const ASSET_TYPE_TAG_COLORS: Record<string, string> = {
  api_tool: 'cyan',
  chat_service: 'blue',
  data_asset: 'arcoblue',
  dataset: 'magenta',
  mcp_tool: 'cyan',
  multi_agent: 'purple',
  prompt: 'orange',
  skill: 'green',
  solution_asset: 'orange',
  solution_manifest: 'orange',
  solution: 'orange',
  structured_service: 'blue',
  tool: 'cyan',
  tool_provider: 'cyan',
  workflow: 'arcoblue',
}

export const getWorkbenchAssetTypeLabel = (assetType: string, t: Translate) => {
  return t(ASSET_TYPE_LABEL_KEYS[assetType] || 'nav.assets')
}

export const getWorkbenchAssetTypeTagColor = (assetType: string) => {
  return ASSET_TYPE_TAG_COLORS[assetType] || 'gray'
}
