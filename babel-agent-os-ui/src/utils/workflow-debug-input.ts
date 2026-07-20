/**
 * Returns whether a value is genuinely absent for a required workflow-debug input.
 *
 * Do not use a truthiness check here: `0` and `false` are valid values for numeric
 * and boolean workflow inputs respectively.
 */
export const isWorkflowDebugRequiredValueMissing = (value: unknown) => {
  if (value === undefined || value === null) return true
  if (typeof value === 'string') return value.trim().length === 0
  if (typeof value === 'number') return Number.isNaN(value)
  return false
}
