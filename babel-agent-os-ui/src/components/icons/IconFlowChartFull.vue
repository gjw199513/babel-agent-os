<script setup lang="ts">
// 1.定义图标参数
defineProps({
  size: {
    type: Number,
    default: 16,
  },
  color: {
    type: String,
    default: 'currentColor',
  },
})
</script>

<template>
  <span class="arco-icon" :style="{ fontSize: `${size}px`, color: color }">
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      stroke="currentColor"
      class="arco-icon-svg"
      stroke-width="4"
      stroke-linecap="butt"
      stroke-linejoin="miter"
    >
      <path d="M24 8H44V16H24V8Z" fill="currentColor" />
      <path d="M8 32H28V40H8V32Z" fill="currentColor" />
      <path d="M8 20H18V28H8V20Z" fill="currentColor" />
      <path d="M34 24L34 32" stroke-linecap="butt" />
      <path d="M24 16V23H18V20" stroke-linecap="butt" />
      <path d="M18 28L18 32" stroke-linecap="butt" />
    </svg>
  </span>
</template>