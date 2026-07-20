export const isSchemaObjectType = (type?: string) => type === 'object' || type === 'list[object]'

const isEmptyValue = (value: any) =>
  value === undefined ||
  value === null ||
  value === '' ||
  (Array.isArray(value) && value.length === 0)

export const validateStructuredValue = (
  field: Record<string, any>,
  value: any,
  path = field.name || '对象',
): string | null => {
  const type = String(field.type || '').toLowerCase()
  if (type === 'list[object]') {
    if (!Array.isArray(value)) return field.required ? `${path}不能为空` : null
    for (let index = 0; index < value.length; index += 1) {
      const error = validateStructuredValue(
        { ...field, type: 'object' },
        value[index],
        `${path}[${index + 1}]`,
      )
      if (error) return error
    }
    return field.required && value.length === 0 ? `${path}不能为空` : null
  }
  if (type !== 'object') return null

  const objectValue = value && typeof value === 'object' && !Array.isArray(value) ? value : {}
  for (const [name, property] of Object.entries(field.properties || {}) as [
    string,
    Record<string, any>,
  ][]) {
    const propertyValue = objectValue[name]
    if (property.required && isEmptyValue(propertyValue)) return `${path}.${name}不能为空`
    const nestedError = validateStructuredValue(
      { ...property, name: `${path}.${name}` },
      propertyValue,
      `${path}.${name}`,
    )
    if (nestedError) return nestedError
  }
  return null
}
