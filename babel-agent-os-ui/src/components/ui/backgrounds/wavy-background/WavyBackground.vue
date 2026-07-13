<template>
  <div :class="containerClass" :style="{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }">
    <canvas id="canvas" ref="canvasRef" :style="{
      position: 'absolute',
      top: 0,
      left: 0,
      zIndex: 0,
      width: '100%',
      height: '100%',
      filter: isSafari ? `blur(${blur}px)` : undefined
    }"></canvas>
    <div :class="className" :style="{ position: 'relative', zIndex: 10 }">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { createNoise3D } from 'simplex-noise';
import { ref, onMounted, onBeforeUnmount, computed, watch } from 'vue';
import { templateRef } from '@vueuse/core';

interface WavyBackgroundProps {
  className?: string;
  containerClass?: string;
  colors?: string[];
  waveWidth?: number;
  backgroundFill?: string;
  blur?: number;
  speed?: 'slow' | 'fast';
  waveOpacity?: number;
  [key: string]: any;
}

const props = withDefaults(defineProps<WavyBackgroundProps>(), {
  className: '',
  colors: () => ['#38bdf8', '#818cf8', '#c084fc', '#e879f9', '#22d3ee'],
  waveWidth: 50,
  backgroundFill: 'black',
  blur: 10,
  speed: 'fast',
  waveOpacity: 0.5
});

// 波浪速度
const waveSpeed = computed(() => {
  return props.speed === 'slow' ? 0.001 : 0.002;
});

const noise = createNoise3D();

// Declare variables with null
let w: number,
  h: number,
  nt = 0,
  ctx: CanvasRenderingContext2D | null = null;
let animationId: number;

const canvasRef = templateRef<HTMLCanvasElement | null>('canvasRef');

function init() {
  const canvas = canvasRef.value;
  if (canvas) {
    ctx = canvas.getContext('2d');
    if (ctx) {
      const parent = canvasRef.value.parentElement;
      if (parent) {
        w = ctx.canvas.width = parent.clientWidth;
        h = ctx.canvas.height = parent.clientHeight;
      }

      ctx.filter = `blur(${props.blur}px)`;
      window.onresize = () => {
        if (parent) {
          w = ctx!.canvas.width = parent.clientWidth;
          h = ctx!.canvas.height = parent.clientHeight;
        }
        ctx!.filter = `blur(${props.blur}px)`;
      };
      render();
    }
  }
}

function drawWave(n: number) {
  nt += waveSpeed.value;
  const colors = props.colors;

  for (let i = 0; i < n; i++) {
    ctx!.beginPath();
    ctx!.lineWidth = props.waveWidth;
    ctx!.strokeStyle = colors[i % colors.length];

    for (let x = 0; x < w; x += 5) {
      // 使用默认频率和振幅设置
      const frequencyMultiplier = 800;
      const amplitudeMultiplier = 100;
      const noiseStep = 0.3;
      const y = noise(x / frequencyMultiplier, noiseStep * i, nt) * amplitudeMultiplier;
      ctx!.lineTo(x, y + h * 0.5);
    }

    ctx!.stroke();
    ctx!.closePath();
  }
}

function render() {
  if (ctx) {
    ctx.fillStyle = props.backgroundFill;
    ctx.globalAlpha = props.waveOpacity;
    ctx.fillRect(0, 0, w, h);
    // 默认波浪数量为5
    drawWave(5);
    animationId = requestAnimationFrame(render);
  }
}

// 监听属性变化，重新渲染
watch([
  () => props.colors,
  () => props.speed,
  () => props.blur,
  () => props.waveOpacity,
  () => props.waveWidth,
  () => props.backgroundFill
], () => {
  // 属性变化时不需要重新初始化，因为render函数中会使用最新的值
}, { deep: true });

onBeforeUnmount(() => {
  cancelAnimationFrame(animationId);
});

const isSafari = ref(false);
onMounted(() => {
  isSafari.value =
    typeof window !== 'undefined' &&
    navigator.userAgent.includes('Safari') &&
    !navigator.userAgent.includes('Chrome');

  init();
});
</script>
