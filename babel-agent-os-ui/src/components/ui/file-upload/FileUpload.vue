<template>
  <div :class="cn('w-full', $props.class)" @dragover.prevent="handleEnter" @dragleave="handleLeave"
    @drop.prevent="handleDrop" @mouseover="handleEnter" @mouseleave="handleLeave">
    <div class="group/file relative block w-full cursor-pointer overflow-hidden rounded-lg p-6" @click="handleClick">
      <input ref="fileInputRef" type="file" class="hidden" :multiple="multiple" :accept="accept" @change="onFileChange"
        :disabled="!accept || accept === ''" />

      <!-- Grid pattern -->
      <div
        class="pointer-events-none absolute inset-0 [mask-image:radial-gradient(ellipse_at_center,white,transparent)]">
        <slot />
      </div>

      <!-- Content -->
      <div class="flex flex-col items-center justify-center">
        <p class="relative z-20 font-sans text-base font-bold text-neutral-700 dark:text-neutral-300">
          {{ t('fileUpload.title') }}
        </p>
        <p class="relative z-20 mt-2 font-sans text-base font-normal text-neutral-400 dark:text-neutral-400">
          <template v-if="!accept || accept === ''">
            <span class="text-orange-500">{{ t('fileUpload.needAllowedTypes') }}</span>
          </template>
          <template v-else>
            {{ t('fileUpload.dropOrClick') }}
            <span v-if="accept" class="text-xs block mt-1">{{ t('fileUpload.supportedFormats', { formats: formatAcceptTypes }) }}</span>
            <span v-if="multiple" class="text-xs block mt-1">{{ t('fileUpload.multipleSupported') }}</span>
          </template>
        </p>

        <div class="relative mx-auto mt-6 w-full max-w-xl space-y-4">
          <div v-for="(file, idx) in files" :key="`file-${idx}`"
            class="relative z-40 mx-auto flex w-full flex-col items-start justify-start overflow-hidden rounded-md bg-white p-4 shadow-sm md:h-24 dark:bg-neutral-900">
            <div class="flex w-full items-center justify-between gap-4">
              <div class="flex items-center max-w-xs">
                <div class="mr-2">
                  <icon-file v-if="isDocumentFile(file.type)" class="text-blue-500" />
                  <icon-image v-else-if="isImageFile(file.type)" class="text-green-500" />
                  <icon-code-block v-else-if="isCodeFile(file.type)" class="text-purple-500" />
                  <icon-file-zip v-else-if="isArchiveFile(file.type)" class="text-orange-500" />
                  <icon-file-audio v-else-if="isAudioFile(file.type)" class="text-cyan-500" />
                  <icon-video-camera v-else-if="isVideoFile(file.type)" class="text-red-500" />
                  <icon-file v-else class="text-gray-500" />
                </div>
                <p class="truncate text-base text-neutral-700 dark:text-neutral-300">
                  {{ file.name }}
                </p>
              </div>
              <div class="flex items-center gap-2">
                <p
                  class="w-fit shrink-0 rounded-lg px-2 py-1 text-sm text-neutral-600 shadow-input dark:bg-neutral-800 dark:text-white">
                  {{ formatFileSize(file.size) }}
                </p>
                <a-button type="text" status="danger" size="mini" @click.stop="removeFile(idx)">
                  <template #icon>
                    <icon-delete />
                  </template>
                </a-button>
              </div>
            </div>

            <div
              class="mt-2 flex w-full flex-col items-start justify-between text-sm text-neutral-600 md:flex-row md:items-center dark:text-neutral-400">
              <p class="rounded-md bg-gray-100 px-1.5 py-1 text-sm dark:bg-neutral-800">
                {{ getFileTypeName(file.type, file.name) }}
              </p>
              <p>
                {{ t('fileUpload.modifiedAt', { time: formatDate(file.lastModified) }) }}
              </p>
            </div>
          </div>

          <template v-if="!files.length">
            <div v-if="!accept || accept === ''"
              class="relative z-40 mx-auto mt-4 flex h-24 w-full max-w-32 items-center justify-center rounded-md bg-white shadow-[0px_10px_50px_rgba(0,0,0,0.1)] dark:bg-neutral-900">
              <icon-exclamation-circle class="text-orange-500 text-2xl" />
            </div>
            <div v-else
              class="relative z-40 mx-auto mt-4 flex h-24 w-full max-w-32 items-center justify-center rounded-md bg-white shadow-[0px_10px_50px_rgba(0,0,0,0.1)] group-hover/file:shadow-2xl dark:bg-neutral-900"
              :class="isActive ? 'translate-x-5 -translate-y-5 opacity-90' : ''">
              <icon-upload class="text-neutral-600 dark:text-neutral-400" />
            </div>

            <div
              class="absolute inset-0 z-30 mx-auto mt-4 flex h-24 w-full max-w-32 items-center justify-center rounded-md border border-dashed border-sky-400 bg-transparent transition-opacity"
              :class="{ 'opacity-100': isActive && accept && accept !== '', 'opacity-0': !isActive || !accept || accept === '' }">
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script lang="ts" setup>
import type { HTMLAttributes } from "vue";
import { ref, computed } from "vue";
import { useI18n } from "vue-i18n";
import { cn } from "@/lib/utils";

interface FileUploadProps {
  class?: HTMLAttributes["class"];
  multiple?: boolean;
  accept?: string;
}

const props = withDefaults(defineProps<FileUploadProps>(), {
  multiple: false,
  accept: '',
});

const emit = defineEmits<{
  (e: "onChange", files: File[]): void;
}>();

const fileInputRef = ref<HTMLInputElement | null>(null);
const files = ref<File[]>([]);
const isActive = ref<boolean>(false);
const { t, locale } = useI18n();

// 格式化显示的文件类型
const formatAcceptTypes = computed(() => {
  if (!props.accept) return '';
  return props.accept.split(',').join(', ');
});

function formatFileSize(size: number): string {
  if (size < 1024) {
    return `${size} B`;
  } else if (size < 1024 * 1024) {
    return `${(size / 1024).toFixed(1)} KB`;
  } else if (size < 1024 * 1024 * 1024) {
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  } else {
    return `${(size / (1024 * 1024 * 1024)).toFixed(1)} GB`;
  }
}

function formatDate(timestamp: number): string {
  const date = new Date(timestamp);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  // 今天内的显示时:分
  if (diffDay < 1 && now.getDate() === date.getDate()) {
    return `${t('fileUpload.today')} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
  }
  // 昨天的显示昨天
  if (diffDay === 1 || (diffDay < 2 && now.getDate() !== date.getDate())) {
    return `${t('fileUpload.yesterday')} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
  }
  // 一周内的显示星期几
  if (diffDay < 7) {
    const weekdayKeys = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
    return `${t(`fileUpload.weekdays.${weekdayKeys[date.getDay()]}`)} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
  }
  // 其他显示完整日期
  return date.toLocaleDateString(locale.value, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  });
}

// 文件类型判断函数
function isDocumentFile(type: string): boolean {
  return /pdf|doc|docx|ppt|pptx|xls|xlsx|txt|rtf|application\/pdf|msword|vnd\.openxmlformats|vnd\.ms-powerpoint|vnd\.ms-excel/.test(type.toLowerCase());
}

function isImageFile(type: string): boolean {
  return /image\//.test(type.toLowerCase()) || /\.(jpg|jpeg|png|gif|bmp|webp|svg)$/.test(type.toLowerCase());
}

function isCodeFile(type: string): boolean {
  return /javascript|json|xml|html|css|csv|text\/plain|application\/json|text\/html|text\/css|text\/csv/.test(type.toLowerCase()) ||
    /\.(js|jsx|ts|tsx|html|css|scss|json|xml|yaml|yml|md|py|java|go|c|cpp|csharp|php|rb|rust)$/.test(type.toLowerCase());
}

function isArchiveFile(type: string): boolean {
  return /zip|rar|tar|gzip|application\/zip|application\/x-rar|application\/x-tar|application\/gzip/.test(type.toLowerCase()) ||
    /\.(zip|rar|tar|gz|7z)$/.test(type.toLowerCase());
}

function isAudioFile(type: string): boolean {
  return /audio\/|\.mp3|\.wav|\.ogg|\.flac|\.aac/.test(type.toLowerCase());
}

function isVideoFile(type: string): boolean {
  return /video\/|\.mp4|\.mov|\.avi|\.mkv|\.wmv|\.flv/.test(type.toLowerCase());
}

// 获取友好的文件类型名称
function getFileTypeName(type: string, fileName: string): string {
  if (!type || type === 'application/octet-stream') {
    // 尝试从文件名获取扩展名
    const extension = fileName.split('.').pop()?.toLowerCase();
    if (extension) {
      switch (extension) {
        case 'pdf': return t('fileUpload.types.pdf');
        case 'doc':
        case 'docx': return t('fileUpload.types.word');
        case 'xls':
        case 'xlsx': return t('fileUpload.types.excel');
        case 'ppt':
        case 'pptx': return t('fileUpload.types.powerpoint');
        case 'jpg':
        case 'jpeg':
        case 'png':
        case 'gif': return t('fileUpload.types.image');
        case 'mp3':
        case 'wav': return t('fileUpload.types.audio');
        case 'mp4':
        case 'mov': return t('fileUpload.types.video');
        case 'zip':
        case 'rar': return t('fileUpload.types.archive');
        default: return t('fileUpload.types.generic', { type: extension?.toUpperCase() || t('fileUpload.types.unknown') });
      }
    }
    return t('fileUpload.types.unknown');
  }

  // 根据MIME类型提供友好名称
  if (isDocumentFile(type)) {
    if (type.includes('pdf')) return t('fileUpload.types.pdf');
    if (type.includes('word') || type.includes('doc')) return t('fileUpload.types.word');
    if (type.includes('excel') || type.includes('sheet')) return t('fileUpload.types.excel');
    if (type.includes('powerpoint') || type.includes('presentation')) return t('fileUpload.types.powerpoint');
    return t('fileUpload.types.document');
  }
  if (isImageFile(type)) return t('fileUpload.types.image');
  if (isCodeFile(type)) {
    if (type.includes('json')) return t('fileUpload.types.json');
    if (type.includes('html')) return t('fileUpload.types.html');
    if (type.includes('css')) return t('fileUpload.types.css');
    if (type.includes('javascript')) return t('fileUpload.types.javascript');
    return t('fileUpload.types.code');
  }
  if (isArchiveFile(type)) return t('fileUpload.types.archive');
  if (isAudioFile(type)) return t('fileUpload.types.audio');
  if (isVideoFile(type)) return t('fileUpload.types.video');

  return type;
}

function handleFileChange(newFiles: File[]) {
  // 如果不允许多文件，则替换现有文件
  if (!props.multiple) {
    files.value = newFiles;
  } else {
    files.value = [...files.value, ...newFiles];
  }
  emit("onChange", files.value);
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement;
  if (!input.files) return;
  handleFileChange(Array.from(input.files));
}

function handleClick() {
  if (!props.accept || props.accept === '') {
    // 如果没有设置文件类型，禁止点击上传
    return;
  }
  fileInputRef.value?.click();
}

function handleEnter() {
  if (!props.accept || props.accept === '') {
    // 如果没有设置文件类型，禁止拖放上传
    return;
  }
  isActive.value = true;
}

function handleLeave() {
  isActive.value = false;
}

function handleDrop(e: DragEvent) {
  isActive.value = false;

  // 如果没有设置文件类型，禁止拖放上传
  if (!props.accept || props.accept === '') {
    return;
  }

  if (!e.dataTransfer?.files) return;

  const droppedFiles = Array.from(e.dataTransfer.files);

  // 检查文件类型
  if (props.accept) {
    const allowedTypes = props.accept.split(',').map(type => type.trim().toLowerCase());
    const validFiles = droppedFiles.filter(file => {
      const extension = '.' + file.name.split('.').pop()?.toLowerCase();
      return allowedTypes.some(type => {
        // 如果类型以点开始，就当作扩展名，否则当作MIME类型
        if (type.startsWith('.')) {
          return extension === type;
        } else {
          return file.type.includes(type);
        }
      });
    });

    if (validFiles.length < droppedFiles.length) {
      alert(t('fileUpload.unsupportedFiltered'));
    }

    handleFileChange(validFiles);
  } else {
    handleFileChange(droppedFiles);
  }
}

function removeFile(index: number) {
  files.value = files.value.filter((_, idx) => idx !== index);
  emit("onChange", files.value);
}
</script>

<style scoped>
.group-hover\/file\:shadow-2xl:hover {
  box-shadow: 0px 10px 20px rgba(0, 0, 0, 0.25);
}

.transition-opacity {
  transition: opacity 0.3s ease;
}

.translate-x-5 {
  transform: translateX(1.25rem);
}

.-translate-y-5 {
  transform: translateY(-1.25rem);
}

.opacity-90 {
  opacity: 0.9;
}
</style>
