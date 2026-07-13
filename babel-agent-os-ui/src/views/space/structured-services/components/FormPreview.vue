import { ref, watch, computed, nextTick } from 'vue'
import type { FieldRule, FormInstance } from '@arco-design/web-vue'; // Added FormInstance and FieldRule
import { Message } from '@arco-design/web-vue'
// ... (other imports like API client, models, etc. if they exist)

// Props definition (assuming it exists)
const props = defineProps<{
  startNode: any // WorkflowNode | null
  assistantConfig: any // StructuredServiceConfigType
  initialValues?: Record<string, any>
  // Add other props if they exist, e.g., workflowLoading, etc.
}>()

const emit = defineEmits(['run', 'update:values'])

const formRef = ref<FormInstance | null>(null); // Ensure this ref is defined for the a-form

const inputValues = ref<Record<string, any>>(JSON.parse(JSON.stringify(props.initialValues || {})))
const uploadedFilesMap = ref<Record<string, any[]>>({}) // Assuming this is how you track uploaded files
const fileInputRefs = ref<Record<string, any>>({}); // For handling file uploads

// Function to get input configuration (you should have this or similar)
const getInputConfig = (inputName: string) => {
  return props.assistantConfig.config.inputs[inputName] || {}
}

// NEW: Function to generate validation rules for an input field
const generateInputRules = (input: any, config: any): FieldRule[] => {
  const rules: FieldRule[] = [];
  if (config.required) {
    const baseMessage = `${config.label || input.name} 是必填项`;

    if (config.componentType === 'input-tag') {
      rules.push({
        required: true, // Still useful for a-form-item's own asterisk logic if not using custom label slot
        type: 'array', // For a-input-tag, the value is an array
        validator: (value, callback) => {
          if (!value || value.length === 0) {
            callback(baseMessage);
          } else {
            callback();
          }
        },
      });
    } else if (config.componentType === 'upload') {
      rules.push({
        required: true, // For a-form-item's asterisk
        validator: (value, callback) => {
          // 'value' for a-upload might be the file list directly or need custom handling
          // This example assumes 'value' is the list of files for the current form item
          // or relies on uploadedFilesMap if a-upload doesn't directly update the bound model value
          const files = uploadedFilesMap.value[input.name] || []; // Use uploadedFilesMap as the source of truth
          if (files.length === 0) {
            callback(baseMessage);
          } else {
            callback();
          }
        },
      });
    } else {
      // Default rule for other component types (text, number, select, etc.)
      rules.push({ required: true, message: baseMessage });
    }
  }
  // Add other non-required rules here if needed (e.g., type checks, length, etc.)
  return rules;
};

// Watch for external changes to initialValues to update the form
watch(() => props.initialValues, (newValues) => {
  if (newValues) {
    inputValues.value = JSON.parse(JSON.stringify(newValues));
  }
}, { deep: true, immediate: true });

// Emit updates when inputValues change
watch(inputValues, (newValues) => {
  emit('update:values', newValues);
}, { deep: true });

// Example of your existing handleRunWorkflow or similar function, now with validation
const handleRunWorkflow = async () => {
  if (!formRef.value) {
    Message.error('表单引用未就绪');
    return;
  }
  try {
    const validationResult = await formRef.value.validate();
    if (validationResult) { // If validationResult is an object with field names as keys, it means errors exist
      Message.error('请检查表单，有必填项未填写或不符合要求。');
      // Optional: Scroll to the first error field
      const firstErrorFieldKey = Object.keys(validationResult)[0];
      if (firstErrorFieldKey) {
        // Attempt to find the form item DOM element. This might need adjustment based on your HTML structure.
        const errorFormItem = formRef.value.$el.querySelector(`.arco-form-item[data-field="${firstErrorFieldKey}"]`);
        errorFormItem?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      return;
    }
    // If validation passes (validationResult is undefined or null)
    emit('run', JSON.parse(JSON.stringify(inputValues.value)));
  } catch (error) {
    // This catch block is for unexpected errors during the validate() call itself,
    // not for validation failures (which are handled by checking validationResult).
    console.error('表单校验时发生意外错误:', error);
    Message.error('表单校验时发生意外错误，请稍后重试。');
  }
};

// ... (rest of your existing script setup, including validateInputTagOnEnter, formatFloatTag, etc.)
// Make sure to pass `input` and `config` to `generateInputRules` when binding to :rules in the template.
// Also, ensure your <a-form> has :ref="formRef" and :model="inputValues".