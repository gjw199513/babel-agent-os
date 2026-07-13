<template>
  <div ref="containerRef" class="relative size-full overflow-hidden will-change-transform" :style="{ background }">
    <canvas ref="canvasRef" class="absolute inset-0 size-full" />
  </div>
</template>

<script setup lang="ts">
import { useRafFn, templateRef } from '@vueuse/core';
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';

// 组件名称
defineOptions({
  name: 'SparklesBackground'
});

interface Props {
  background?: string;
  particleColor?: string;
  minSize?: number;
  maxSize?: number;
  speed?: number;
  particleDensity?: number;
}

interface Particle {
  x: number;
  y: number;
  size: number;
  opacity: number;
  vx: number;
  vy: number;
  phase: number;
  phaseSpeed: number;
}

const props = withDefaults(defineProps<Props>(), {
  background: '#0d47a1',
  particleColor: '#ffffff',
  minSize: 1,
  maxSize: 3,
  speed: 4,
  particleDensity: 120,
});

// 监听配置变化
watch(() => props.minSize, regenerateParticles);
watch(() => props.maxSize, regenerateParticles);
watch(() => props.speed, regenerateParticles);
watch(() => props.particleDensity, regenerateParticles);
watch(() => props.particleColor, () => {
  // 颜色变化不需要重新生成粒子
});
watch(() => props.background, () => {
  // 背景颜色变化不需要重新生成粒子
});

const containerRef = templateRef<HTMLElement | null>('containerRef');
const canvasRef = templateRef<HTMLCanvasElement | null>('canvasRef');
const particles = ref<Particle[]>([]);
const ctx = ref<CanvasRenderingContext2D | null>(null);

// 重新生成粒子
function regenerateParticles() {
  generateParticles();
}

// Adjust canvas size on mount and resize
function resizeCanvas() {
  if (!canvasRef.value || !containerRef.value) return;

  const dpr = window.devicePixelRatio || 1;
  const rect = containerRef.value.getBoundingClientRect();

  canvasRef.value.width = rect.width * dpr;
  canvasRef.value.height = rect.height * dpr;

  if (ctx.value) {
    ctx.value.scale(dpr, dpr);
  }
}

function generateParticles(): void {
  const newParticles: Particle[] = [];
  const count = props.particleDensity || 120;

  for (let i = 0; i < count; i++) {
    const baseSpeed = 0.05;
    const speedVariance = Math.random() * 0.3 + 0.7;
    const minSize = props.minSize || 1;
    const maxSize = Math.max((props.maxSize || 3), minSize + 0.5);
    const speedFactor = props.speed || 4;

    newParticles.push({
      x: Math.random() * 100,
      y: Math.random() * 100,
      size: Math.random() * (maxSize - minSize) + minSize,
      opacity: Math.random() * 0.5 + 0.3,
      vx: (Math.random() - 0.5) * baseSpeed * speedVariance * speedFactor,
      vy: ((Math.random() - 0.5) * baseSpeed - baseSpeed * 0.3) * speedVariance * speedFactor,
      phase: Math.random() * Math.PI * 2,
      phaseSpeed: 0.015,
    });
  }

  particles.value = newParticles;
}

function updateAndDrawParticles() {
  if (!ctx.value || !canvasRef.value) return;

  const canvas = canvasRef.value;
  ctx.value.clearRect(0, 0, canvas.width / window.devicePixelRatio, canvas.height / window.devicePixelRatio);

  particles.value = particles.value.map((particle) => {
    // 应用速度因子来调整移动速度
    const speedFactor = props.speed || 4;
    let newX = particle.x + particle.vx * (speedFactor / 4);
    let newY = particle.y + particle.vy * (speedFactor / 4);

    if (newX < -2) newX = 102;
    if (newX > 102) newX = -2;
    if (newY < -2) newY = 102;
    if (newY > 102) newY = -2;

    const newPhase = (particle.phase + particle.phaseSpeed) % (Math.PI * 2);
    const opacity = 0.3 + (Math.sin(newPhase) * 0.3 + 0.3);

    // Draw particle
    const particleColor = props.particleColor || '#ffffff';
    ctx.value!.beginPath();
    ctx.value!.arc(
      (newX * canvas.width / window.devicePixelRatio) / 100,
      (newY * canvas.height / window.devicePixelRatio) / 100,
      particle.size,
      0,
      Math.PI * 2,
    );

    // 处理十六进制颜色
    if (particleColor.startsWith('#')) {
      const hex = particleColor.substring(1);
      const r = parseInt(hex.substring(0, 2), 16);
      const g = parseInt(hex.substring(2, 4), 16);
      const b = parseInt(hex.substring(4, 6), 16);
      ctx.value!.fillStyle = `rgba(${r}, ${g}, ${b}, ${opacity})`;
    } else {
      // 处理其他颜色格式
      ctx.value!.fillStyle = `${particleColor}${Math.floor(opacity * 255)
      .toString(16)
      .padStart(2, '0')}`;
    }

    ctx.value!.fill();

    return {
      ...particle,
      x: newX,
      y: newY,
      phase: newPhase,
      opacity,
    };
  });
}

const { pause, resume } = useRafFn(updateAndDrawParticles, { immediate: false });

// Handle window resize
let resizeObserver: ResizeObserver | undefined;

onMounted(() => {
  if (!canvasRef.value) return;

  ctx.value = canvasRef.value.getContext('2d');
  resizeCanvas();
  generateParticles();

  // Set up resize observer
  resizeObserver = new ResizeObserver(resizeCanvas);
  if (containerRef.value) {
    resizeObserver.observe(containerRef.value);
  }

  resume();
});

onBeforeUnmount(() => {
  pause();
  if (resizeObserver && containerRef.value) {
    resizeObserver.unobserve(containerRef.value);
  }
});
</script>
