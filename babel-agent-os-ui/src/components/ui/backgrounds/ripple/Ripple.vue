<template>
  <div class="absolute inset-0">
    <RippleCircle v-for="index in numberOfCircles" :key="index"
      :opacity="baseCircleOpacity - index * circleOpacityDowngradeRatio"
      :size="baseCircleSize + index * spaceBetweenCircle" :animation-delay="index * waveSpeed"
      :border-style="index === numberOfCircles - 1 ? 'dashed' : 'solid'"
      :class="cn(circleClass, getCircleColorClass(index))" :style="getCircleColorStyle(index)" />
  </div>
</template>

<script setup lang="ts">
import { cn } from '@/lib/utils';
import { computed } from 'vue';
import RippleCircle from './RippleCircle.vue';

interface Props {
  baseCircleSize?: number;
  baseCircleOpacity?: number;
  spaceBetweenCircle?: number;
  circleOpacityDowngradeRatio?: number;
  circleClass?: string;
  waveSpeed?: number;
  numberOfCircles?: number;
  color?: string;
  customColor?: string;
}

const props = withDefaults(defineProps<Props>(), {
  baseCircleSize: 210,
  baseCircleOpacity: 0.24,
  circleOpacityDowngradeRatio: 0.03,
  waveSpeed: 80,
  spaceBetweenCircle: 70,
  numberOfCircles: 7,
  color: 'primary',
  customColor: '#0099ff'
});

// 根据索引返回不同的颜色类，实现彩色效果
const getCircleColorClass = (index: number) => {
  if (props.color === 'rainbow') {
    // 彩虹色模式
    const colors = ['text-red-500', 'text-orange-500', 'text-yellow-500', 'text-green-500', 'text-blue-500', 'text-indigo-500', 'text-purple-500'];
    return colors[index % colors.length];
  } else if (props.color === 'primary') {
    // 默认主题色
    return 'text-primary-500';
  } else {
    // 自定义颜色，不使用类名
    return '';
  }
};

// 获取自定义颜色样式
const getCircleColorStyle = (index: number) => {
  if (props.color === 'custom' && props.customColor) {
    // 创建自定义颜色的微小变化，增加视觉效果
    const color = props.customColor;
    // 使用内联样式设置颜色
    return { color: color };
  }
  return {};
};
</script>
