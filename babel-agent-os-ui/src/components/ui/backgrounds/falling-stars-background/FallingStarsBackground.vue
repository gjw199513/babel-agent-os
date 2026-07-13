<template>
  <div ref="containerRef" :class="cn('w-full h-full relative overflow-hidden', props.class)">
    <canvas ref="canvasRef" class="absolute inset-0 w-full h-full"></canvas>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { cn } from '@/lib/utils';
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';

interface FallingStarsBackgroundProps {
  class?: string;
  color?: string;
  count?: number;
}

const props = withDefaults(defineProps<FallingStarsBackgroundProps>(), {
  color: '#FFF',
  count: 200
});

interface Star {
  x: number;
  y: number;
  size: number;
  speed: number;
  trail: { x: number; y: number }[];
  angle: number;
}

const containerRef = ref<HTMLDivElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);
let ctx: CanvasRenderingContext2D | null = null;
let width = 0;
let height = 0;
let animationFrameId: number;
let stars: Star[] = [];

// 初始化流星
function initStars() {
  stars = [];
  for (let i = 0; i < props.count; i++) {
    const star = createStar();
    // 随机初始化流星位置，使它们不全部从顶部开始
    star.x = Math.random() * width;
    star.y = Math.random() * height;
    stars.push(star);
  }
}

// 创建一个流星
function createStar() {
  const angle = Math.PI / 4 + (Math.random() * Math.PI / 4); // 45-90度角
  const size = Math.random() * 3 + 1;
  const speed = Math.random() * 6 + 2;

  const star: Star = {
    x: Math.random() * width,
    y: 0,
    size,
    speed,
    trail: [],
    angle
  };

  // 初始化尾迹
  const trailLength = 20;
  for (let i = 0; i < trailLength; i++) {
    star.trail.push({ x: star.x, y: star.y });
  }

  return star;
}

// 动画循环
function animate() {
  if (!ctx) return;

  // 以半透明方式清除画布，形成拖尾效果
  ctx.fillStyle = 'rgba(0, 0, 0, 0.2)';
  ctx.fillRect(0, 0, width, height);

  // 更新和绘制流星
  for (let i = stars.length - 1; i >= 0; i--) {
    const star = stars[i];

    // 更新流星位置
    star.x += Math.cos(star.angle) * star.speed;
    star.y += Math.sin(star.angle) * star.speed;

    // 更新尾迹
    star.trail.unshift({ x: star.x, y: star.y });
    if (star.trail.length > 20) { // 固定的尾迹长度
      star.trail.pop();
    }

    // 如果流星飞出了画布，重新创建一个
    if (star.x > width || star.y > height) {
      stars[i] = createStar();
      continue;
    }

    // 绘制流星尾迹
    ctx.beginPath();
    ctx.moveTo(star.trail[0].x, star.trail[0].y);

    for (let j = 1; j < star.trail.length; j++) {
      ctx.lineTo(star.trail[j].x, star.trail[j].y);
    }

    // 创建尾迹渐变
    const gradient = ctx.createLinearGradient(
      star.trail[0].x, star.trail[0].y,
      star.trail[star.trail.length - 1].x, star.trail[star.trail.length - 1].y
    );
    gradient.addColorStop(0, props.color);
    gradient.addColorStop(1, `${props.color}00`); // 尾部完全透明

    ctx.strokeStyle = gradient;
    ctx.lineWidth = star.size;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.stroke();

    // 绘制流星头部
    ctx.beginPath();
    ctx.arc(star.x, star.y, star.size * 1.5, 0, Math.PI * 2);
    ctx.fillStyle = props.color;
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

  initStars();
}

onMounted(() => {
  if (!canvasRef.value) return;

  ctx = canvasRef.value.getContext('2d');
  resizeCanvas();

  window.addEventListener('resize', resizeCanvas);
  animationFrameId = requestAnimationFrame(animate);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCanvas);
  cancelAnimationFrame(animationFrameId);
});

// 监听count属性变化
watch(() => props.count, (newCount) => {
  if (containerRef.value && canvasRef.value) {
    initStars();
  }
}, { immediate: false });
</script>