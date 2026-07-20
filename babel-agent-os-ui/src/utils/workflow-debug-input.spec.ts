import { describe, expect, it } from 'vitest'

import { isWorkflowDebugRequiredValueMissing } from './workflow-debug-input'

describe('workflow debug required input validation', () => {
  it.each([0, -1, 0.5, false, true, '0', [], {}])(
    'accepts %j as a supplied required value',
    (value) => {
      expect(isWorkflowDebugRequiredValueMissing(value)).toBe(false)
    },
  )

  it.each([undefined, null, '', '   ', Number.NaN])(
    'rejects %j as a missing required value',
    (value) => {
      expect(isWorkflowDebugRequiredValueMissing(value)).toBe(true)
    },
  )
})
