<template>
  <div class="absolute inset-0 -z-10 w-full h-full bg-transparent overflow-hidden" :style="{ opacity: opacity }"
    v-if="backgroundType !== 'none'">
    <LiquidBackground v-if="backgroundType === 'liquid-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps" />
    <AuroraBackground v-else-if="backgroundType === 'aurora-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps" />
    <Sparkles v-else-if="backgroundType === 'sparkles'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps" />
    <div v-else-if="backgroundType === 'pattern-background'" class="absolute inset-0 w-full h-full">
      <PatternBackground v-bind="backgroundProps" class="w-full h-full">
      </PatternBackground>
    </div>
    <InteractiveGridPattern v-else-if="backgroundType === 'interactive-grid-pattern'"
      class="absolute inset-0 w-full h-full" v-bind="backgroundProps">
    </InteractiveGridPattern>
    <FlickeringGrid v-else-if="backgroundType === 'flickering-grid'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </FlickeringGrid>
    <WarpBackground v-else-if="backgroundType === 'warp-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
      <div class="w-full h-full"></div>
    </WarpBackground>
    <WavyBackground v-else-if="backgroundType === 'wavy-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </WavyBackground>
    <BlackHoleBackground v-else-if="backgroundType === 'black-hole-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </BlackHoleBackground>
    <BubblesBackground v-else-if="backgroundType === 'bubbles-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </BubblesBackground>
    <FallingStarsBackground v-else-if="backgroundType === 'falling-stars-background'"
      class="absolute inset-0 w-full h-full" v-bind="backgroundProps"
      :style="backgroundType === 'falling-stars-background' ? 'background: linear-gradient(to bottom, #0f2027, #203a43, #2c5364)' : ''">
    </FallingStarsBackground>
    <ParticleWhirlpool v-else-if="backgroundType === 'particle-whirlpool'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </ParticleWhirlpool>
    <ParticlesBackground v-else-if="backgroundType === 'particles-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </ParticlesBackground>
    <VortexBackground v-else-if="backgroundType === 'vortex-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </VortexBackground>
    <LampEffect v-else-if="backgroundType === 'lamp-effect'" class="absolute inset-0 w-full h-full"
      :intensity="backgroundProps.intensity || 0.7" :color="backgroundProps.color || '#00CCFF'"
      :delay="backgroundProps.delay" :duration="backgroundProps.duration" :className="backgroundProps.className">
    </LampEffect>
    <Ripple v-else-if="backgroundType === 'ripple'" class="absolute inset-0 w-full h-full" v-bind="backgroundProps">
    </Ripple>
    <Tetris v-else-if="backgroundType === 'tetris'" class="absolute inset-0 w-full h-full"
      :squareColor="backgroundProps['square-color'] || '#165dff'" :base="backgroundProps.base || 10"></Tetris>
    <ImageBackground v-else-if="backgroundType === 'image-background'" class="absolute inset-0 w-full h-full"
      v-bind="backgroundProps">
    </ImageBackground>

    <!-- 未识别的背景类型 -->
    <div v-else
      class="absolute inset-0 w-full h-full flex items-center justify-center bg-gray-800 text-white text-opacity-50">
      不支持的背景类型: {{ backgroundType }}
    </div>
  </div>
  <!-- 显示无背景选项 -->
  <div v-else class="absolute inset-0 -z-10 w-full h-full bg-transparent">
    <!-- 无背景情况下显示的内容 -->
  </div>
</template>

<script setup lang="ts">
import {
  LiquidBackground,
  AuroraBackground,
  Sparkles,
  WarpBackground,
  WavyBackground,
  Ripple,
  BlackHoleBackground,
  BubblesBackground,
  FallingStarsBackground,
  ParticleWhirlpool,
  ParticlesBackground,
  VortexBackground,
  LampEffect,
  Tetris,
  FlickeringGrid,
  InteractiveGridPattern,
  PatternBackground,
  ImageBackground
} from '@/components/ui/backgrounds'
import { computed, ref, watch, onMounted } from 'vue';

// 定义组件属性
interface Props {
  backgroundType: string;
  backgroundProps: Record<string, any>;
  opacity?: number;
  debug?: boolean;
}

// 设置默认值
const props = withDefaults(defineProps<Props>(), {
  backgroundType: 'none',
  backgroundProps: () => ({}),
  opacity: 0.7,
  debug: false
})

// 设置完成
</script>

<style scoped>
/* 如果需要自定义样式可以在这里添加 */
</style>