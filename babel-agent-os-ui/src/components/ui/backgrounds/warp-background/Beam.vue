<template>
  <div ref="beamRef" :style="{
    '--beam-width': props.width,
    '--beam-x': props.x,
    '--beam-aspect-ratio': ar,
    '--beam-color': `hsl(${hue} 80% 60%)`,
    '--beam-delay': `${props.delay}s`,
    '--beam-duration': `${props.duration}s`
  }" class="beam"></div>
</template>

<script lang="ts" setup>
import { computed } from "vue";

interface Props {
  width: string | number;
  x: string | number;
  delay: number;
  duration: number;
}
const props = defineProps<Props>();

const hue = computed(() => Math.floor(Math.random() * 360));
const ar = computed(() => Math.floor(Math.random() * 10) + 1);
</script>

<style scoped>
.beam {
  position: absolute;
  left: var(--beam-x);
  top: 0;
  width: var(--beam-width);
  aspect-ratio: 1 / var(--beam-aspect-ratio);
  background: linear-gradient(var(--beam-color), transparent);
  transform: translateX(-50%) translateY(100vh);
  animation: beam-move var(--beam-duration) linear var(--beam-delay) infinite;
}

@keyframes beam-move {
  0% {
    transform: translateX(-50%) translateY(100vh);
  }

  100% {
    transform: translateX(-50%) translateY(-100%);
  }
}
</style>
