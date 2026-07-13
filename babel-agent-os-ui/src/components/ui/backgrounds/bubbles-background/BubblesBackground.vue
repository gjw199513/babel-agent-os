<template>
  <div ref="containerRef" :class="cn('w-full h-full relative overflow-hidden', props.class)"
    :style="{ filter: props.blur ? `blur(${props.blur}px)` : 'none' }">
    <canvas ref="canvasRef" class="absolute inset-0 w-full h-full"></canvas>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { cn } from '@/lib/utils';
import { ref, onMounted, onBeforeUnmount } from 'vue';

interface BubblesBackgroundProps {
  class?: string;
  blur?: number;
}

const props = withDefaults(defineProps<BubblesBackgroundProps>(), {
  blur: 0
});

interface Bubble {
  x: number;
  y: number;
  size: number;
  speed: number;
  color: string;
  alpha: number;
  sway: number;
  swaySpeed: number;
  swayPhase: number;
}

const containerRef = ref<HTMLDivElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);
let ctx: CanvasRenderingContext2D | null = null;
let width = 0;
let height = 0;
let animationFrameId: number;
let bubbles: Bubble[] = [];

// 初始化气泡
function initBubbles() {
  bubbles = [];
  for (let i = 0; i < 50; i++) {
    createBubble(true);
  }
}

// 创建一个气泡
function createBubble(randomY = false) {
  const size = Math.random() * 50 + 10;
  const bubble: Bubble = {
    x: Math.random() * width,
    y: randomY ? Math.random() * height : height + size,
    size,
    speed: (Math.random() * 1 + 0.5) * 2,
    color: ['#ffffff', '#f0f0f0', '#e0e0e0'][Math.floor(Math.random() * 3)],
    alpha: Math.random() * 0.5 + 0.1,
    sway: Math.random() * 15 + 5,
    swaySpeed: Math.random() * 0.02 + 0.005,
    swayPhase: Math.random() * Math.PI * 2
  };
  bubbles.push(bubble);
  return bubble;
}

// 动画循环
function animate() {
  if (!ctx) return;

  // 清除画布
  ctx.clearRect(0, 0, width, height);

  // 更新和绘制气泡
  for (let i = bubbles.length - 1; i >= 0; i--) {
    const bubble = bubbles[i];

    // 更新气泡位置
    bubble.y -= bubble.speed;
    bubble.swayPhase += bubble.swaySpeed;
    bubble.x += Math.sin(bubble.swayPhase) * bubble.sway * 0.05;

    // 如果气泡飘出了画布，移除它并创建一个新的
    if (bubble.y + bubble.size < 0) {
      bubbles.splice(i, 1);
      createBubble();
      continue;
    }

    // 绘制气泡
    ctx.beginPath();
    ctx.arc(bubble.x, bubble.y, bubble.size, 0, Math.PI * 2);
    ctx.fillStyle = `${bubble.color}${Math.floor(bubble.alpha * 255).toString(16).padStart(2, '0')}`;
    ctx.fill();

    // 绘制气泡的高光效果
    ctx.beginPath();
    ctx.arc(
      bubble.x - bubble.size * 0.3,
      bubble.y - bubble.size * 0.3,
      bubble.size * 0.2,
      0,
      Math.PI * 2
    );
    ctx.fillStyle = `#ffffff${Math.floor(bubble.alpha * 1.5 * 255).toString(16).padStart(2, '0')}`;
    ctx.fill();
  }

  animationFrameId = requestAnimationFrame(animate);
}

// 调整画布大小
function resizeCanvas() {
  if (!containerRef.value || !canvasRef.value) return;

  const rect = containerRef.value.getBoundingClientRect();
  width = rect.width;
  height = rect.height;

  const dpr = window.devicePixelRatio || 1;
  canvasRef.value.width = width * dpr;
  canvasRef.value.height = height * dpr;

  if (ctx) {
    ctx.scale(dpr, dpr);
  }

  initBubbles();
}

onMounted(() => {
  if (!canvasRef.value) return;

  ctx = canvasRef.value.getContext('2d', { alpha: true });
  resizeCanvas();

  window.addEventListener('resize', resizeCanvas);
  animationFrameId = requestAnimationFrame(animate);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCanvas);
  cancelAnimationFrame(animationFrameId);
});
</script>