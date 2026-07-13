<template>
  <div :class="cn(
    'relative w-full h-full overflow-hidden bg-zinc-50 dark:bg-zinc-900 transition-bg',
    props.class,
  )">
    <div :class="cn(
      'absolute inset-0 w-full h-full overflow-hidden filter blur-[8px] opacity-80',
      '[--aurora:repeating-linear-gradient(100deg,rgb(59,130,246)_10%,rgb(165,180,252)_15%,rgb(147,197,253)_20%,rgb(221,214,254)_25%,rgb(96,165,250)_30%)]',
      '[background-image:var(--aurora)] [background-size:300%,_200%] [background-position:50%_50%,50%_50%]',
      'aurora-gradient-animation',
    )"></div>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { cn } from '@/lib/utils';

interface AuroraBackgroundProps {
  radialGradient?: boolean;
  class?: string;
}

const props = withDefaults(defineProps<AuroraBackgroundProps>(), {
  radialGradient: true,
});
</script>

<style scoped>
.aurora-gradient-animation {
  animation: animate-aurora 12s linear infinite;
}

@keyframes animate-aurora {
  0% {
    background-position: 0% 0%;
  }

  50% {
    background-position: 100% 100%;
  }

  100% {
    background-position: 0% 0%;
  }
}
</style>
