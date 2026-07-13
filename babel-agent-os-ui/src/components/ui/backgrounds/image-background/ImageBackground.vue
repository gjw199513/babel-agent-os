<template>
  <div :class="containerClass" :style="containerStyle">
    <div class="image-container" :style="imageStyle">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, type CSSProperties } from 'vue';

interface ImageBackgroundProps {
  src?: string;
  blur?: number;
  class?: string;
  containerClass?: string;
  opacity?: number;
}

const props = withDefaults(defineProps<ImageBackgroundProps>(), {
  src: '',
  blur: 0,
  opacity: 1
});

const containerStyle = computed<CSSProperties>(() => {
  return {
    position: 'relative',
    width: '100%',
    height: '100%',
    overflow: 'hidden'
  };
});

const imageStyle = computed<CSSProperties>(() => {
  return {
    position: 'absolute',
    top: 0,
    left: 0,
    width: '100%',
    height: '100%',
    backgroundImage: props.src ? `url(${props.src})` : 'none',
    backgroundSize: 'cover',
    backgroundPosition: 'center',
    filter: props.blur > 0 ? `blur(${props.blur}px)` : 'none',
    opacity: props.opacity,
    zIndex: 0
  };
});
</script>

<style scoped>
.image-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
}

.image-container > :deep(*) {
  position: relative;
  z-index: 10;
}
</style>
