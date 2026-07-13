<template>
  <Transition appear name="fade">
    <div :style="{
      '--cell': `${cellSize}px`,
      '--rows': rows - 1,
    }" :class="cn('relative w-full ', props.class)">
      <div ref="el" class="absolute inset-0 grid auto-rows-[--cell] justify-center -space-y-px">
        <div v-for="(row, rowIndex) in grid" :key="rowIndex"
          class="grid flex-1 auto-cols-[--cell] grid-flow-col -space-x-px">
          <div v-for="(cell, cellIndex) in row" :key="cellIndex" :style="{
            '--border-color': colorTheme[100],
            '--dark-border-color': colorTheme[900],
          }" class="relative border border-[--border-color] dark:border-[--dark-border-color]">
            <div :style="{
              '--square-color': colorTheme[500],
              '--square-hover-color': colorTheme[400],
              '--dark-square-color': colorTheme[700],
              '--dark-square-hover-color': colorTheme[600],
            }"
              class="absolute inset-0 bg-[--square-color] opacity-0 transition-opacity duration-1000 will-change-[opacity] hover:bg-[--square-hover-color] dark:bg-[--dark-square-color] dark:hover:bg-[--dark-square-hover-color]"
              :class="[cell && 'cursor-pointer opacity-60']" @click="cell && removeCell(rowIndex, cellIndex)" />
          </div>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { useElementSize } from '@vueuse/core';
import { cn } from '@/lib/utils';
import { ref, onMounted, onUnmounted, watch, computed } from 'vue';

interface Props {
  class?: string;
  squareColor: string;
  base: number; // 一排有多少块
}

const props = withDefaults(defineProps<Props>(), {
  base: 8, // 默认一排8块
});

// 自定义颜色计算函数，替代theme-colors模块
const colorTheme = computed(() => {
  const baseHexColor = props.squareColor.startsWith('#')
    ? props.squareColor
    : '#3b82f6'; // 默认蓝色

  // 将十六进制颜色转换为RGB
  const r = parseInt(baseHexColor.slice(1, 3), 16);
  const g = parseInt(baseHexColor.slice(3, 5), 16);
  const b = parseInt(baseHexColor.slice(5, 7), 16);

  // 创建不同亮度的颜色变体
  return {
    100: `rgba(${r}, ${g}, ${b}, 0.1)`,
    400: `rgba(${r}, ${g}, ${b}, 0.4)`,
    500: `rgba(${r}, ${g}, ${b}, 0.5)`,
    600: `rgba(${r}, ${g}, ${b}, 0.6)`,
    700: `rgba(${r}, ${g}, ${b}, 0.7)`,
    900: `rgba(${r}, ${g}, ${b}, 0.9)`
  };
});

const el = ref(null);
const grid = ref<(boolean | null)[][]>([]);
const rows = ref(0);
const cols = ref(0);
const cellSize = ref(0); // 单元格大小

const { width, height } = useElementSize(el);

function createGrid() {
  grid.value = [];

  for (let i = 0; i < rows.value; i++) {
    grid.value.push(new Array(cols.value).fill(null));
  }
}

function createNewCell() {
  const x = Math.floor(Math.random() * cols.value);

  grid.value[0][x] = true;
}

function moveCellsDown() {
  for (let row = rows.value - 1; row >= 0; row--) {
    for (let col = 0; col < cols.value; col++) {
      const cell = grid.value[row][col];
      const nextCell = Array.isArray(grid.value[row + 1]) ? grid.value[row + 1][col] : cell;
      if (cell !== null && nextCell === null) {
        grid.value[row + 1][col] = grid.value[row][col];
        grid.value[row][col] = null;
      }
    }
  }

  setTimeout(() => {
    const isFilled = grid.value[rows.value - 1].every((cell) => cell !== null);
    if (Array.isArray(grid.value[rows.value]) && isFilled) {
      for (let col = 0; col < cols.value; col++) {
        grid.value[rows.value][col] = null;
      }
    }
  }, 500);
}

function clearColumn() {
  const isFilled = grid.value[rows.value - 1].every((cell) => cell === true);
  if (!isFilled) return;

  for (let col = 0; col < cols.value; col++) {
    grid.value[rows.value - 1][col] = null;
  }
}

function removeCell(row: number, col: number) {
  grid.value[row][col] = null;
}

function calcGrid() {
  // 基于容器宽度和base值计算单元格大小
  // base表示一行有多少块，所以单元格大小 = 容器宽度 / base
  cellSize.value = Math.floor(width.value / props.base);

  // 计算行数和列数
  cols.value = props.base; // 列数就是base值
  rows.value = Math.floor(height.value / cellSize.value);

  createGrid();
}

// 监听base属性变化
watch(() => props.base, calcGrid);
watch(width, calcGrid);

// eslint-disable-next-line no-undef
let intervalId: NodeJS.Timeout | undefined;
// eslint-disable-next-line no-undef
let timeoutId: NodeJS.Timeout | undefined;

onMounted(() => {
  timeoutId = setTimeout(calcGrid, 50);

  intervalId = setInterval(() => {
    clearColumn();
    moveCellsDown();
    createNewCell();
  }, 1500);
});

onUnmounted(() => {
  clearInterval(intervalId);
  clearTimeout(timeoutId);
});
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.5s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
