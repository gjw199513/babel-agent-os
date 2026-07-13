<template>
  <div ref="canvasContainerRef" :class="cn(props.class, 'relative w-full h-full')" aria-hidden="true">
    <canvas ref="canvasRef" class="absolute inset-0 w-full h-full"></canvas>
    <div class="absolute inset-0">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch, computed, reactive } from "vue";
import { cn } from '@/lib/utils';

type Circle = {
  x: number;
  y: number;
  translateX: number;
  translateY: number;
  size: number;
  alpha: number;
  targetAlpha: number;
  dx: number;
  dy: number;
  magnetism: number;
};

const props = defineProps({
  color: {
    type: String,
    default: "#FFF"
  },
  quantity: {
    type: Number,
    default: 100
  },
  staticity: {
    type: Number,
    default: 50
  },
  ease: {
    type: Number,
    default: 50
  },
  class: {
    type: String,
    default: ""
  }
});

const canvasRef = ref<HTMLCanvasElement | null>(null);
const canvasContainerRef = ref<HTMLDivElement | null>(null);
const context = ref<CanvasRenderingContext2D | null>(null);
const circles = ref<Circle[]>([]);
const mouse = reactive<{ x: number; y: number }>({ x: 0, y: 0 });
const canvasSize = reactive<{ w: number; h: number }>({ w: 0, h: 0 });
const mousePosition = reactive<{ x: number | null; y: number | null }>({ x: null, y: null });
const pixelRatio = computed(() => window.devicePixelRatio || 1);

const color = computed(() => {
  // Remove the leading '#' if it's present
  let hex = props.color.replace(/^#/, "");

  // If the hex code is 3 characters, expand it to 6 characters
  if (hex.length === 3) {
    hex = hex
      .split("")
      .map((char) => char + char)
      .join("");
  }

  // Parse the r, g, b values from the hex string
  const bigint = parseInt(hex, 16);
  const r = (bigint >> 16) & 255; // Extract the red component
  const g = (bigint >> 8) & 255; // Extract the green component
  const b = bigint & 255; // Extract the blue component

  // Return the RGB values as a string separated by spaces
  return `${r} ${g} ${b}`;
});

onMounted(() => {
  if (canvasRef.value) {
    context.value = canvasRef.value.getContext("2d");
  }

  initCanvas();
  animate();
  window.addEventListener("resize", initCanvas);

  if (canvasContainerRef.value) {
    canvasContainerRef.value.addEventListener("mousemove", onMouseMove);
    canvasContainerRef.value.addEventListener("mouseleave", onMouseLeave);
  }
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", initCanvas);

  if (canvasContainerRef.value) {
    canvasContainerRef.value.removeEventListener("mousemove", onMouseMove);
    canvasContainerRef.value.removeEventListener("mouseleave", onMouseLeave);
  }
});

function onMouseMove(e: MouseEvent) {
  if (canvasContainerRef.value) {
    const rect = canvasContainerRef.value.getBoundingClientRect();
    const { w, h } = canvasSize;
    const x = e.clientX - rect.left - w / 2;
    const y = e.clientY - rect.top - h / 2;

    const inside = x < w / 2 && x > -w / 2 && y < h / 2 && y > -h / 2;
    if (inside) {
      mouse.x = x;
      mouse.y = y;

      mousePosition.x = e.clientX - rect.left;
      mousePosition.y = e.clientY - rect.top;
    }
  }
}

function onMouseLeave() {
  // 慢慢将鼠标位置重置回中心
  const resetSpeed = 0.05;
  const resetAnimation = () => {
    if (Math.abs(mouse.x) < 1 && Math.abs(mouse.y) < 1) {
      mouse.x = 0;
      mouse.y = 0;
      return;
    }

    mouse.x *= (1 - resetSpeed);
    mouse.y *= (1 - resetSpeed);
    requestAnimationFrame(resetAnimation);
  };

  resetAnimation();
}

function initCanvas() {
  resizeCanvas();
  drawParticles();
}

function resizeCanvas() {
  if (canvasContainerRef.value && canvasRef.value && context.value) {
    circles.value.length = 0;
    canvasSize.w = canvasContainerRef.value.offsetWidth;
    canvasSize.h = canvasContainerRef.value.offsetHeight;
    canvasRef.value.width = canvasSize.w * pixelRatio.value;
    canvasRef.value.height = canvasSize.h * pixelRatio.value;
    canvasRef.value.style.width = canvasSize.w + "px";
    canvasRef.value.style.height = canvasSize.h + "px";
    context.value.scale(pixelRatio.value, pixelRatio.value);
  }
}

function circleParams(): Circle {
  const x = Math.floor(Math.random() * canvasSize.w);
  const y = Math.floor(Math.random() * canvasSize.h);
  const translateX = 0;
  const translateY = 0;
  const size = Math.floor(Math.random() * 3) + 1;
  const alpha = 0;
  const targetAlpha = parseFloat((Math.random() * 0.7 + 0.2).toFixed(1));
  const dx = (Math.random() - 0.5) * 0.1;
  const dy = (Math.random() - 0.5) * 0.1;
  const magnetism = 0.1 + Math.random() * 6;
  return {
    x,
    y,
    translateX,
    translateY,
    size,
    alpha,
    targetAlpha,
    dx,
    dy,
    magnetism,
  };
}

function drawCircle(circle: Circle, update = false) {
  if (context.value) {
    const { x, y, translateX, translateY, size, alpha } = circle;
    context.value.translate(translateX, translateY);
    context.value.beginPath();
    context.value.arc(x, y, size, 0, 2 * Math.PI);
    context.value.fillStyle = `rgba(${color.value.split(" ").join(", ")}, ${alpha})`;
    context.value.fill();
    context.value.setTransform(pixelRatio.value, 0, 0, pixelRatio.value, 0, 0);

    if (!update) {
      circles.value.push(circle);
    }
  }
}

function clearContext() {
  if (context.value) {
    context.value.clearRect(0, 0, canvasSize.w, canvasSize.h);
  }
}

function drawParticles() {
  clearContext();
  const particleCount = Math.min(Math.max(20, props.quantity), 300);
  console.log('创建粒子数量:', particleCount);
  for (let i = 0; i < particleCount; i++) {
    const circle = circleParams();
    drawCircle(circle);
  }
}

function remapValue(
  value: number,
  start1: number,
  end1: number,
  start2: number,
  end2: number,
): number {
  const remapped = ((value - start1) * (end2 - start2)) / (end1 - start1) + start2;
  return remapped > 0 ? remapped : 0;
}

function animate() {
  clearContext();
  circles.value.forEach((circle, i) => {
    // Handle the alpha value
    const edge = [
      circle.x + circle.translateX - circle.size, // distance from left edge
      canvasSize.w - circle.x - circle.translateX - circle.size, // distance from right edge
      circle.y + circle.translateY - circle.size, // distance from top edge
      canvasSize.h - circle.y - circle.translateY - circle.size, // distance from bottom edge
    ];

    const closestEdge = edge.reduce((a, b) => Math.min(a, b));
    const remapClosestEdge = parseFloat(remapValue(closestEdge, 0, 20, 0, 1).toFixed(2));

    if (remapClosestEdge > 1) {
      circle.alpha += 0.02;
      if (circle.alpha > circle.targetAlpha) circle.alpha = circle.targetAlpha;
    } else {
      circle.alpha = circle.targetAlpha * remapClosestEdge;
    }

    circle.x += circle.dx;
    circle.y += circle.dy;

    const staticityFactor = Math.max(5, props.staticity);
    const easeFactor = Math.max(5, props.ease);

    circle.translateX +=
      (mouse.x / (staticityFactor / circle.magnetism) - circle.translateX) / easeFactor;
    circle.translateY +=
      (mouse.y / (staticityFactor / circle.magnetism) - circle.translateY) / easeFactor;

    if (
      circle.x < -circle.size ||
      circle.x > canvasSize.w + circle.size ||
      circle.y < -circle.size ||
      circle.y > canvasSize.h + circle.size
    ) {
      circles.value.splice(i, 1);
      const newCircle = circleParams();
      drawCircle(newCircle);
    } else {
      drawCircle(
        {
          ...circle,
          x: circle.x,
          y: circle.y,
          translateX: circle.translateX,
          translateY: circle.translateY,
          alpha: circle.alpha,
        },
        true,
      );
    }
  });
  window.requestAnimationFrame(animate);
}

watch(
  () => [props.quantity, props.staticity, props.ease, props.color],
  () => {
    console.log("属性变化，重新初始化粒子", {
      quantity: props.quantity,
      staticity: props.staticity,
      ease: props.ease
    });
    initCanvas();
  },
  { deep: true }
);
</script>