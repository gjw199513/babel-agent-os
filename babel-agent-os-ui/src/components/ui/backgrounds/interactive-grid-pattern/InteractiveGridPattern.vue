<template>
  <svg :width="gridWidth" :height="gridHeight" :class="svgClass">
    <rect v-for="(_, index) in totalSquares" :key="index" :x="getX(index)" :y="getY(index)" :width="width"
      :height="height" :class="getRectClass(index)" :style="getRectStyle(index)" @mouseenter="handleMouseEnter(index)"
      @mouseleave="handleMouseLeave" />
  </svg>
</template>

<script lang="ts" setup>
import { cn } from '@/lib/utils';
import { ref, computed, type HTMLAttributes } from 'vue';

interface InteractiveGridPatternProps {
  className?: HTMLAttributes['class'];
  squaresClassName?: HTMLAttributes['class'];
  width?: number;
  height?: number;
  horizontalSquares?: number;
  verticalSquares?: number;
  gridColor?: string;
  squareColor?: string;
  opacity?: number;
}

const props = withDefaults(defineProps<InteractiveGridPatternProps>(), {
  width: 40,
  height: 40,
  horizontalSquares: 24,
  verticalSquares: 24,
  gridColor: '#cccccc',
  squareColor: '#165dff',
  opacity: 0.15
});

const horizontal = computed(() => props.horizontalSquares);
const vertical = computed(() => props.verticalSquares);

const totalSquares = computed(() => horizontal.value * vertical.value);

const hoveredSquare = ref<number | null>(null);

const gridWidth = computed(() => props.width * horizontal.value);
const gridHeight = computed(() => props.height * vertical.value);

function getX(index: number) {
  return (index % horizontal.value) * props.width;
}

function getY(index: number) {
  return Math.floor(index / horizontal.value) * props.height;
}

const svgClass = computed(() =>
  cn('absolute inset-0 h-full w-full', props.className),
);

function getRectClass(index: number) {
  return cn(
    'transition-all duration-100 ease-in-out [&:not(:hover)]:duration-1000',
    props.squaresClassName,
  );
}

function getRectStyle(index: number) {
  const isHovered = hoveredSquare.value === index;
  const squareColor = props.squareColor || 'rgba(22, 93, 255, 0.3)';

  // 解析颜色以获取RGB值
  const colorRgba = parseColor(squareColor);

  // 设置默认填充颜色（有一定透明度）
  const defaultFill = colorRgba ?
    `rgba(${colorRgba.r}, ${colorRgba.g}, ${colorRgba.b}, ${props.opacity})` :
    `rgba(22, 93, 255, ${props.opacity})`;

  // 悬停时的填充颜色（更高透明度）
  const hoverFill = colorRgba ?
    `rgba(${colorRgba.r}, ${colorRgba.g}, ${colorRgba.b}, 0.6)` :
    'rgba(22, 93, 255, 0.6)';

  return {
    stroke: props.gridColor || 'rgba(204, 204, 204, 0.5)',
    strokeWidth: '1',
    fill: isHovered ? hoverFill : defaultFill,
  };
}

// 颜色解析辅助函数
function parseColor(color: string) {
  // 处理十六进制颜色
  if (color.startsWith('#')) {
    const hex = color.substring(1);
    if (hex.length === 3) {
      // 处理简写形式 #RGB
      const r = parseInt(hex[0] + hex[0], 16);
      const g = parseInt(hex[1] + hex[1], 16);
      const b = parseInt(hex[2] + hex[2], 16);
      return { r, g, b };
    } else if (hex.length === 6) {
      // 处理完整形式 #RRGGBB
      const r = parseInt(hex.substring(0, 2), 16);
      const g = parseInt(hex.substring(2, 4), 16);
      const b = parseInt(hex.substring(4, 6), 16);
      return { r, g, b };
    }
  }

  // 处理rgb/rgba格式
  const rgbMatch = color.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/);
  if (rgbMatch) {
    return {
      r: parseInt(rgbMatch[1]),
      g: parseInt(rgbMatch[2]),
      b: parseInt(rgbMatch[3]),
      a: rgbMatch[4] ? parseFloat(rgbMatch[4]) : 1
    };
  }

  return null;
}

function handleMouseEnter(index: number) {
  hoveredSquare.value = index;
}

function handleMouseLeave() {
  hoveredSquare.value = null;
}
</script>
