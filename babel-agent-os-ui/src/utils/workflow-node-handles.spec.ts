import { describe, expect, it } from 'vitest'
import { getRightOutputHandleIds, isValidRightOutputHandle } from './workflow-node-handles'

describe('workflow node output handles', () => {
  it('keeps one right-side handle per IF/ELIF group plus ELSE', () => {
    const node = {
      type: 'ifelse',
      data: {
        classes: [
          { branch_type: 'if', source_handle_id: 'if-1' },
          { branch_type: 'elif', group_index: 1, source_handle_id: 'elif-1' },
          { branch_type: 'elif', group_index: 1, source_handle_id: 'elif-duplicate' },
          { branch_type: 'elif', group_index: 2, source_handle_id: 'elif-2' },
        ],
        else_source_handle_id: 'else-1',
      },
    }

    expect(getRightOutputHandleIds(node)).toEqual(['if-1', 'elif-1', 'elif-2', 'else-1'])
    expect(isValidRightOutputHandle(node, 'elif-1')).toBe(true)
    expect(isValidRightOutputHandle(node, 'elif-duplicate')).toBe(false)
    expect(isValidRightOutputHandle(node, 'removed-branch')).toBe(false)
  })

  it('keeps every classifier output handle and rejects an orphan edge', () => {
    const node = {
      node_type: 'question_classifier',
      classes: [
        { source_handle_id: 'class-1' },
        { source_handle_id: 'class-2' },
      ],
    }

    expect(getRightOutputHandleIds(node)).toEqual(['class-1', 'class-2'])
    expect(isValidRightOutputHandle(node, 'class-2')).toBe(true)
    expect(isValidRightOutputHandle(node, null)).toBe(false)
  })

  it('does not restrict ordinary single-output nodes', () => {
    const node = { type: 'llm', data: { outputs: [{ name: 'output' }] } }

    expect(getRightOutputHandleIds(node)).toBeNull()
    expect(isValidRightOutputHandle(node, null)).toBe(true)
  })
})
