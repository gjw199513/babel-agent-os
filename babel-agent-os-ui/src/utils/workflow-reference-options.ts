export interface WorkflowInputReferenceSource {
  name?: unknown
}

export interface WorkflowReferenceOptionGroup {
  label: string
  isGroup: boolean
  options: Array<{ label: string; value: string }>
}

export const createWorkflowInputReferenceOptions = (
  inputs: WorkflowInputReferenceSource[] = [],
  groupLabel = '输入参数',
): WorkflowReferenceOptionGroup[] => [
  {
    label: groupLabel,
    isGroup: true,
    options: inputs
      .map((input) => String(input.name || '').trim())
      .filter(Boolean)
      .map((name) => ({ label: name, value: name })),
  },
]
