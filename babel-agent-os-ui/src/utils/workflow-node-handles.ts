type WorkflowNodeLike = {
  type?: string
  node_type?: string
  data?: {
    node_type?: string
    classes?: Array<{
      branch_type?: string
      group_index?: number
      source_handle_id?: string | null
    }>
    else_source_handle_id?: string | null
    outputs?: Array<{
      name?: string
    }>
  }
  classes?: Array<{
    branch_type?: string
    group_index?: number
    source_handle_id?: string | null
  }>
  else_source_handle_id?: string | null
}

const nodeData = (node: WorkflowNodeLike) => node.data || node

/** Output handles rendered on the right edge for nodes with multiple outputs. */
export const getRightOutputHandleIds = (node: WorkflowNodeLike): string[] | null => {
  const data = nodeData(node)
  const nodeType = String(node.type || node.node_type || data.node_type || '')
  const classes = Array.isArray(data.classes) ? data.classes : []

  if (nodeType === 'ifelse') {
    const ifHandle = classes.find((item) => item.branch_type === 'if')?.source_handle_id
    const elifHandles = Object.values(
      classes
        .filter((item) => item.branch_type === 'elif')
        .reduce<Record<string, string | null | undefined>>((groups, item) => {
          const group = String(item.group_index ?? 0)
          if (!(group in groups)) groups[group] = item.source_handle_id
          return groups
        }, {}),
    )
    return [ifHandle, ...elifHandles, data.else_source_handle_id]
      .filter((handle): handle is string => Boolean(handle))
  }

  if (nodeType === 'question_classifier') {
    return classes
      .map((item) => item.source_handle_id)
      .filter((handle): handle is string => Boolean(handle))
  }

  return null
}

/** Conditional nodes have no fallback output for an unknown handle. */
export const isValidRightOutputHandle = (
  node: WorkflowNodeLike,
  handleId: string | null | undefined,
) => {
  const validHandles = getRightOutputHandleIds(node)
  return validHandles === null || Boolean(handleId && validHandles.includes(String(handleId)))
}
