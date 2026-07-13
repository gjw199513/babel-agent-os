<template>
  <div :class="cn(
    'relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-slate-950 w-full rounded-md z-0',
    className,
  )
    " :style="{
      '--lamp-color': color,
      '--lamp-intensity': intensity,
      '--lamp-position-x': position === 'left' ? '25%' : position === 'right' ? '75%' : '50%',
      '--lamp-position-y': position === 'top' ? '25%' : position === 'bottom' ? '75%' : '50%',
    }">
    <div class="relative isolate z-0 flex w-full flex-1 scale-y-125 items-center justify-center">
      <!-- Conic Gradient -->
      <div :style="{
        backgroundImage: `conic-gradient(var(--conic-position), var(--tw-gradient-stops))`,
        opacity: `calc(var(--lamp-intensity) * 0.7)`,
        left: `calc(var(--lamp-position-x) - 30%)`
      }"
        class="animate-conic-gradient bg-gradient-conic absolute inset-auto right-1/2 h-56 w-60 overflow-visible from-lamp-color via-transparent to-transparent text-white [--conic-position:from_70deg_at_center_top]">
        <div
          class="absolute bottom-0 left-0 z-20 h-40 w-full bg-slate-950 [mask-image:linear-gradient(to_top,white,transparent)]" />
        <div
          class="absolute bottom-0 left-0 z-20 h-full w-40 bg-slate-950 [mask-image:linear-gradient(to_right,white,transparent)]" />
      </div>

      <div :style="{
        backgroundImage: `conic-gradient(var(--conic-position), var(--tw-gradient-stops))`,
        opacity: `calc(var(--lamp-intensity) * 0.7)`,
        right: `calc(var(--lamp-position-x) - 30%)`
      }"
        class="animate-conic-gradient bg-gradient-conic absolute inset-auto left-1/2 h-56 w-60 from-transparent via-transparent to-lamp-color text-white [--conic-position:from_290deg_at_center_top]">
        <div
          class="absolute bottom-0 right-0 z-20 h-full w-40 bg-slate-950 [mask-image:linear-gradient(to_left,white,transparent)]" />
        <div
          class="absolute bottom-0 right-0 z-20 h-40 w-full bg-slate-950 [mask-image:linear-gradient(to_top,white,transparent)]" />
      </div>

      <div class="absolute top-1/2 h-48 w-full translate-y-12 scale-x-150 bg-slate-950 blur-2xl"></div>

      <div class="absolute top-1/2 z-50 h-48 w-full bg-transparent opacity-10 backdrop-blur-md"></div>

      <div :style="{
        opacity: `calc(var(--lamp-intensity) * 0.7)`,
        left: `var(--lamp-position-x)`,
        transform: `translateX(-50%) translateY(-50%)`,
        top: `var(--lamp-position-y)`
      }" class="absolute inset-auto z-50 h-36 w-[28rem] rounded-full bg-lamp-color blur-3xl"></div>

      <!-- Spotlight -->
      <div :style="{
        opacity: `calc(var(--lamp-intensity) * 0.8)`,
        left: `var(--lamp-position-x)`,
        transform: `translateX(-50%) translateY(-24px)`,
        top: `var(--lamp-position-y)`
      }" class="animate-spotlight absolute inset-auto z-30 h-36 w-32 rounded-full bg-lamp-color blur-2xl"></div>

      <!-- Glowing Line -->
      <div :style="{
        opacity: `calc(var(--lamp-intensity) * 1)`,
        left: `var(--lamp-position-x)`,
        transform: `translateX(-50%) translateY(-28px)`,
        top: `var(--lamp-position-y)`
      }" class="animate-glowing-line absolute inset-auto z-50 h-0.5 w-60 bg-lamp-color"></div>

      <div class="absolute inset-auto z-40 h-44 w-full translate-y-[-12.5rem] bg-slate-950"></div>
    </div>

    <div class="relative z-50 flex -translate-y-80 flex-col items-center px-5">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

// 添加cn工具函数
const cn = (...classes: any[]) => {
  return classes.filter(Boolean).join(' ');
};

interface Props {
  intensity: number;
  color: string;
  position: string;
  delay?: number;
  duration?: number;
  className?: string;
}

const props = withDefaults(defineProps<Props>(), {
  intensity: 0.5,
  color: '#00CCFF', // 默认使用青色
  position: 'center',
  delay: 0.5,
  duration: 0.8,
  className: ''
});

const durationInSeconds = computed(() => `${props.duration}s`);
const delayInSeconds = computed(() => `${props.delay}s`);
</script>

<style scoped>
/* 添加颜色自定义 */
.bg-lamp-color {
  background-color: var(--lamp-color, #00CCFF);
}

.from-lamp-color {
  --tw-gradient-from: var(--lamp-color, #00CCFF) var(--tw-gradient-from-position);
  --tw-gradient-to: rgb(0 0 0 / 0) var(--tw-gradient-to-position);
  --tw-gradient-stops: var(--tw-gradient-from), var(--tw-gradient-to);
}

.to-lamp-color {
  --tw-gradient-to: var(--lamp-color, #00CCFF) var(--tw-gradient-to-position);
}

/* Spotlight Animation */
.animate-spotlight {
  animation: spotlight-anim ease-in-out v-bind(durationInSeconds) forwards;
  animation-delay: v-bind(delayInSeconds);
}

/* Glowing Line Animation */
.animate-glowing-line {
  animation: glowing-line-anim ease-in-out v-bind(durationInSeconds) forwards;
  animation-delay: v-bind(delayInSeconds);
}

/* Conic Gradient Animation */
.animate-conic-gradient {
  animation: conic-gradient-anim ease-in-out v-bind(durationInSeconds) forwards;
  animation-delay: v-bind(delayInSeconds);
}

/* Keyframes for Spotlight */
@keyframes spotlight-anim {
  from {
    width: 8rem;
  }

  to {
    width: 16rem;
  }
}

/* Keyframes for Glowing Line */
@keyframes glowing-line-anim {
  from {
    width: 15rem;
  }

  to {
    width: 30rem;
  }
}

/* Keyframes for Conic Gradient */
@keyframes conic-gradient-anim {
  from {
    opacity: 0.5;
    width: 15rem;
  }

  to {
    opacity: 1;
    width: 30rem;
  }
}

/* Gradients and background */
.bg-gradient-conic {
  background-image: conic-gradient(var(--tw-gradient-stops));
}

.bg-slate-950 {
  background-color: rgb(2 6 23);
}
</style>