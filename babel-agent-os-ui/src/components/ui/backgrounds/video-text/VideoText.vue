<template>
  <div class="relative w-full h-full" :class="props.class">
    <div class="absolute inset-0 flex items-center justify-center" :style="{
      maskImage: dataUrlMask,
      WebkitMaskImage: dataUrlMask,
      WebkitMaskSize: 'contain',
      maskRepeat: 'no-repeat',
      WebkitMaskRepeat: 'no-repeat',
      maskPosition: 'center',
      WebkitMaskPosition: 'center',
    }">
      <!-- 如果有视频源，则显示视频 -->
      <video v-if="hasValidSrc && !videoError" class="w-full h-full object-cover" :autoplay="autoPlay" :muted="muted"
        :loop="loop" :preload="preload" @error="handleVideoError">
        <source :src="src" />
        Your browser does not support the video tag.
      </video>

      <!-- 如果没有视频源或视频加载错误，显示渐变背景 -->
      <div v-else class="w-full h-full object-cover bg-gradient-to-r from-blue-500 to-purple-600"></div>
    </div>

    <!-- 实际文本内容 -->
    <div class="absolute inset-0 flex items-center justify-center pointer-events-none">
      <span class="text-4xl font-bold text-transparent" :style="{ color: 'transparent' }">
        <slot>{{ defaultText }}</slot>
      </span>
    </div>

    <span class="sr-only">{{ defaultText }}</span>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch, computed, useSlots } from 'vue';

interface Props {
  src?: string;
  class?: string;
  autoPlay?: boolean;
  muted?: boolean;
  loop?: boolean;
  preload?: 'auto' | 'metadata' | 'none';
  fontSize?: string | number;
  fontWeight?: string | number;
  textAnchor?: string;
  dominantBaseline?: string;
  fontFamily?: string;
  defaultText?: string;
}

const props = withDefaults(defineProps<Props>(), {
  src: '',
  class: '',
  autoPlay: true,
  muted: true,
  loop: true,
  preload: 'auto',
  fontSize: 20,
  fontWeight: 'bold',
  textAnchor: 'middle',
  dominantBaseline: 'middle',
  fontFamily: 'sans-serif',
  defaultText: 'BABEL_AGENT_OS',
});

const slots = useSlots();

// 视频加载错误状态
const videoError = ref(false);

// 检查是否有有效的视频源
const hasValidSrc = computed(() => {
  return !!props.src && typeof props.src === 'string' && props.src.length > 0;
});

// 处理视频加载错误
function handleVideoError() {
  videoError.value = true;
  console.warn('Video failed to load:', props.src);
}

const svgMask = ref('');

const dataUrlMask = computed(() => {
  try {
    return `url("data:image/svg+xml,${encodeURIComponent(svgMask.value)}")`;
  } catch (e) {
    // 如果编码失败，返回空值
    return '';
  }
});

function updateSvgMask() {
  try {
    const responsiveFontSize = typeof props.fontSize === 'number' ? `${props.fontSize}vw` : props.fontSize;
    const safeContent = props.defaultText.replace(/[<>&"']/g, (c) => {
      return {
        '<': '&lt;',
        '>': '&gt;',
        '&': '&amp;',
        '"': '&quot;',
        "'": '&apos;'
      }[c] || c;
    });

    svgMask.value = `<svg xmlns='http://www.w3.org/2000/svg' width='100%' height='100%'><text x='50%' y='50%' font-size='${responsiveFontSize}' font-weight='${props.fontWeight}' text-anchor='${props.textAnchor}' dominant-baseline='${props.dominantBaseline}' font-family='${props.fontFamily}'>${safeContent}</text></svg>`;
  } catch (e) {
    // 出错时设置一个简单的SVG
    svgMask.value = `<svg xmlns='http://www.w3.org/2000/svg' width='100%' height='100%'><text x='50%' y='50%' text-anchor='middle'>${props.defaultText}</text></svg>`;
  }
}

// 防抖更新SVG掩码
let updateTimeout: number | null = null;
function debouncedUpdateSvgMask() {
  if (updateTimeout) {
    clearTimeout(updateTimeout);
  }
  updateTimeout = window.setTimeout(() => {
    updateSvgMask();
    updateTimeout = null;
  }, 100);
}

watch(() => props.defaultText, debouncedUpdateSvgMask);

watch(
  () => [
    props.fontSize,
    props.fontWeight,
    props.textAnchor,
    props.dominantBaseline,
    props.fontFamily,
  ],
  debouncedUpdateSvgMask
);

onMounted(() => {
  updateSvgMask();
  window.addEventListener('resize', debouncedUpdateSvgMask);
});

onUnmounted(() => {
  if (updateTimeout) {
    clearTimeout(updateTimeout);
  }
  window.removeEventListener('resize', debouncedUpdateSvgMask);
});
</script>
