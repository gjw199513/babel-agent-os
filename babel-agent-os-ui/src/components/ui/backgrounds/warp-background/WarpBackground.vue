<template>
  <div :class="cn('relative', props.class)" ref="containerRef">
    <div :style="{
      '--perspective': `${props.perspective}px`,
      '--grid-color': props.gridColor,
      '--beam-size': `${props.beamSize}%`,
    }" class="warp-container">
      <!-- TOP -->
      <div class="warp-grid warp-top">
        <Beam v-for="(beam, index) in topBeams" :key="`top-${index}`" :width="`${props.beamSize}%`"
          :x="`${beam.x * props.beamSize}%`" :delay="beam.delay" :duration="props.beamDuration" />
      </div>
      <!-- BOTTOM -->
      <div class="warp-grid warp-bottom">
        <Beam v-for="(beam, index) in bottomBeams" :key="`bottom-${index}`" :width="`${props.beamSize}%`"
          :x="`${beam.x * props.beamSize}%`" :delay="beam.delay" :duration="props.beamDuration" />
      </div>
      <!-- LEFT -->
      <div class="warp-grid warp-left">
        <Beam v-for="(beam, index) in leftBeams" :key="`left-${index}`" :width="`${props.beamSize}%`"
          :x="`${beam.x * props.beamSize}%`" :delay="beam.delay" :duration="props.beamDuration" />
      </div>
      <!-- RIGHT -->
      <div class="warp-grid warp-right">
        <Beam v-for="(beam, index) in rightBeams" :key="`right-${index}`" :width="`${props.beamSize}%`"
          :x="`${beam.x * props.beamSize}%`" :delay="beam.delay" :duration="props.beamDuration" />
      </div>
    </div>

    <div class="relative z-10">
      <slot />
    </div>
  </div>
</template>

<script lang="ts" setup>
import { cn } from '@/lib/utils';
import Beam from './Beam.vue';
import { computed, onMounted, ref, watch } from 'vue';

interface Props {
  perspective?: number;
  beamsPerSide?: number;
  beamSize?: number;
  beamDelayMax?: number;
  beamDelayMin?: number;
  beamDuration?: number;
  gridColor?: string;
  class?: string;
}

const props = withDefaults(defineProps<Props>(), {
  perspective: 100,
  beamsPerSide: 3,
  beamSize: 5,
  beamDelayMax: 3,
  beamDelayMin: 0,
  beamDuration: 3,
  gridColor: 'rgba(200, 200, 200, 0.3)', // 默认使用明确的颜色，而不是CSS变量
});

const containerRef = ref<HTMLElement | null>(null);

// 生成光束数据
function generateBeams() {
  const beams = [];
  const cellsPerSide = Math.floor(100 / props.beamSize);
  const step = cellsPerSide / props.beamsPerSide;

  for (let i = 0; i < props.beamsPerSide; i++) {
    const x = Math.floor(i * step);
    const delay = Math.random() * (props.beamDelayMax - props.beamDelayMin) + props.beamDelayMin;
    beams.push({ x, delay });
  }
  return beams;
}

// 定义响应式的光束数组
const topBeams = ref(generateBeams());
const bottomBeams = ref(generateBeams());
const leftBeams = ref(generateBeams());
const rightBeams = ref(generateBeams());

// 当属性变化时重新生成光束
watch([
  () => props.beamsPerSide,
  () => props.beamSize,
  () => props.beamDelayMax,
  () => props.beamDelayMin
], () => {
  topBeams.value = generateBeams();
  bottomBeams.value = generateBeams();
  leftBeams.value = generateBeams();
  rightBeams.value = generateBeams();
}, { immediate: true });

</script>

<style scoped>
.warp-container {
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
  clip-path: inset(0);
  container-type: size;
  perspective: var(--perspective);
  transform-style: preserve-3d;
  pointer-events: none;
}

.warp-grid {
  position: absolute;
  background-size: var(--beam-size) var(--beam-size);
  background-image:
    linear-gradient(var(--grid-color) 0 1px, transparent 1px var(--beam-size)),
    linear-gradient(90deg, var(--grid-color) 0 1px, transparent 1px var(--beam-size));
  background-position: 50% -0.5px, 50% 50%;
  transform-style: preserve-3d;
  container-type: inline-size;
}

.warp-top {
  width: 100%;
  height: 100vh;
  transform-origin: 50% 0%;
  transform: rotateX(-90deg);
}

.warp-bottom {
  width: 100%;
  height: 100vh;
  transform-origin: 50% 0%;
  transform: rotateX(-90deg);
  top: 100%;
}

.warp-left {
  width: 100vh;
  height: 100vh;
  transform-origin: 0% 0%;
  transform: rotate(90deg) rotateX(-90deg);
  left: 0;
  top: 0;
}

.warp-right {
  width: 100vh;
  height: 100vh;
  transform-origin: 100% 0%;
  transform: rotate(-90deg) rotateX(-90deg);
  right: 0;
  top: 0;
}
</style>
