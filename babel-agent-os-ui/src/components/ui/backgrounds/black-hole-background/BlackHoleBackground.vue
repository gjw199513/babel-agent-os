<template>
  <div ref="containerRef" :class="cn('w-full h-full relative overflow-hidden', props.class)">
    <canvas ref="canvasRef" class="absolute inset-0 w-full h-full"></canvas>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { cn } from '@/lib/utils';
import { ref, onMounted, onBeforeUnmount } from 'vue';

interface BlackHoleBackgroundProps {
  class?: string;
  strokeColor?: string;
  numberOfLines?: number;
  numberOfDiscs?: number;
  particleRGBColor?: [number, number, number];
}

const props = withDefaults(defineProps<BlackHoleBackgroundProps>(), {
  strokeColor: "#737373",
  numberOfLines: 50,
  numberOfDiscs: 50,
  particleRGBColor: () => [255, 255, 255]
});

const containerRef = ref<HTMLDivElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);
let ctx: CanvasRenderingContext2D | null = null;
let width = 0;
let height = 0;
let animationFrameId: number;
let particles: Array<{
  x: number;
  y: number;
  size: number;
  speedX: number;
  speedY: number;
  angle: number;
  velocity: number;
  distance: number;
}> = [];

function getParticleColor() {
  const [r, g, b] = props.particleRGBColor;
  return `rgb(${r}, ${g}, ${b})`;
}

// 初始化粒子
function initParticles() {
  particles = [];
  const holeRadius = 120; // 固定黑洞半径
  const particleSize = 2; // 固定粒子大小
  const particleCount = props.numberOfLines * 6; // 使用线数量来计算粒子数量

  for (let i = 0; i < particleCount; i++) {
    // 随机生成粒子位置，避免黑洞中心区域
    const distance = Math.random() * ((width > height ? width : height) / 2) + holeRadius;
    const angle = Math.random() * Math.PI * 2;
    particles.push({
      x: width / 2 + Math.cos(angle) * distance,
      y: height / 2 + Math.sin(angle) * distance,
      size: Math.random() * particleSize + 0.5,
      speedX: 0,
      speedY: 0,
      angle,
      velocity: Math.random() * 1 + 0.2,
      distance
    });
  }
}

// 绘制黑洞结构
function drawBlackHoleStructure() {
  if (!ctx) return;

  const centerX = width / 2;
  const centerY = height / 2;
  const maxRadius = Math.min(width, height) * 0.4;

  // 绘制同心圆
  for (let i = 0; i < props.numberOfDiscs; i++) {
    const radius = maxRadius * (1 - i / props.numberOfDiscs);
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
    ctx.strokeStyle = props.strokeColor;
    ctx.lineWidth = 0.5;
    ctx.stroke();
  }

  // 绘制辐射线
  for (let i = 0; i < props.numberOfLines; i++) {
    const angle = (i / props.numberOfLines) * Math.PI * 2;
    ctx.beginPath();
    ctx.moveTo(centerX, centerY);
    ctx.lineTo(
      centerX + Math.cos(angle) * maxRadius,
      centerY + Math.sin(angle) * maxRadius
    );
    ctx.strokeStyle = props.strokeColor;
    ctx.lineWidth = 0.5;
    ctx.stroke();
  }
}

// 动画循环
function animate() {
  if (!ctx) return;

  // 清除画布
  ctx.clearRect(0, 0, width, height);

  // 绘制黑洞结构
  drawBlackHoleStructure();

  // 更新粒子位置，实现向黑洞中心移动的效果
  const holeRadius = 120;
  const particleColor = getParticleColor();

  particles.forEach((p, i) => {
    // 计算粒子到黑洞中心的距离
    const dx = p.x - width / 2;
    const dy = p.y - height / 2;
    const distance = Math.sqrt(dx * dx + dy * dy);

    // 粒子已经进入黑洞，重新生成在外围
    if (distance < holeRadius / 2) {
      const newDistance = Math.random() * ((width > height ? width : height) / 2) + holeRadius;
      const newAngle = Math.random() * Math.PI * 2;
      p.x = width / 2 + Math.cos(newAngle) * newDistance;
      p.y = height / 2 + Math.sin(newAngle) * newDistance;
      p.distance = newDistance;
      p.angle = newAngle;
    } else {
      // 计算吸引力，距离越近，吸引力越大
      const force = 0.5 * (1 - distance / (width > height ? width : height));
      const angle = Math.atan2(dy, dx);

      // 更新速度和位置
      p.speedX = -Math.cos(angle) * force * p.velocity;
      p.speedY = -Math.sin(angle) * force * p.velocity;
      p.x += p.speedX;
      p.y += p.speedY;
    }

    // 绘制粒子
    if (ctx) {
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);

    // 根据距离设置粒子透明度
    const opacity = 1 - distance / (width > height ? width : height);
      ctx.fillStyle = `${particleColor}${Math.floor(opacity * 255).toString(16).padStart(2, '0')}`;
    ctx.fill();
    }
  });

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

  initParticles();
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
</script>