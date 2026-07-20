<template>
  <div class="bg-component-config-panel">
    <a-form :model="configModel" layout="vertical" size="small">
      <!-- 动态渲染配置项 -->
      <template v-for="(field, index) in configFields" :key="index">
        <!-- 如果存在条件，检查条件是否满足 -->
        <template v-if="!field.condition || field.condition(configModel)">
          <!-- 颜色选择器 -->
          <a-form-item v-if="field.type === 'color'" :field="field.name" :label="field.label">
            <a-color-picker v-model="configModel[field.name]" :default-value="field.defaultValue"
              @change="updateConfig(field.name, $event)" />
          </a-form-item>

          <!-- 多颜色选择器 -->
          <a-form-item v-else-if="field.type === 'color-list'" :field="field.name" :label="field.label">
            <div class="space-y-2">
              <div v-for="(color, colorIndex) in getColorList(field.name)" :key="colorIndex"
                class="flex items-center space-x-2">
                <a-color-picker v-model="getColorList(field.name)[colorIndex]"
                  @change="updateColorInList(field.name, colorIndex, $event)" />
                <a-button type="text" status="danger" @click="removeColorFromList(field.name, colorIndex)">
                  <template #icon><icon-delete /></template>
                </a-button>
              </div>
              <div class="flex justify-start mt-2">
                <a-button type="outline" size="small" @click="addColorToList(field.name)">
                  <template #icon><icon-plus /></template>
                  添加颜色
                </a-button>
              </div>
            </div>
          </a-form-item>

          <!-- 数字输入框 -->
          <a-form-item v-else-if="field.type === 'number'" :field="field.name" :label="field.label">
            <a-input-number v-model="configModel[field.name]" :default-value="field.defaultValue"
              :min="field.min || undefined" :max="field.max || undefined" :step="field.step || 1" class="w-full"
              @change="updateConfig(field.name, $event)" />
          </a-form-item>

          <!-- 滑动条 -->
          <a-form-item v-else-if="field.type === 'slider'" :field="field.name" :label="field.label">
            <a-slider v-model="configModel[field.name]" :default-value="field.defaultValue" :min="field.min || 0"
              :max="field.max || 100" :step="field.step || 1" show-ticks @change="updateConfig(field.name, $event)" />
          </a-form-item>

          <!-- 选择框 -->
          <a-form-item v-else-if="field.type === 'select'" :field="field.name" :label="field.label">
            <a-select v-model="configModel[field.name]" :default-value="field.defaultValue" class="w-full"
              @change="updateConfig(field.name, $event)">
              <a-option v-for="option in field.options || []" :key="option.value" :value="option.value">
                {{ option.label }}
              </a-option>
            </a-select>
          </a-form-item>

          <!-- 开关 -->
          <a-form-item v-else-if="field.type === 'switch'" :field="field.name" :label="field.label">
            <a-switch v-model="configModel[field.name]" :default-checked="!!field.defaultValue"
              @change="updateConfig(field.name, $event)" />
          </a-form-item>

          <!-- URL上传器 -->
          <a-form-item v-else-if="field.type === 'url'" :field="field.name" :label="field.label">
            <div class="flex items-center space-x-2">
              <a-input v-model="configModel[field.name]" :default-value="field.defaultValue"
                @change="updateConfig(field.name, $event)" placeholder="URL地址" class="flex-1" />
              <a-upload action="/upload-files/image" :show-file-list="false" :multiple="false" :limit="1"
                accept="image/*, video/*" @success="handleUploadSuccess($event, field.name)"
                @progress="handleUploadProgress($event, field.name)">
                <template #upload-button>
                  <a-button :loading="uploadingStatus[field.name]">
                    <template #icon>
                      <icon-upload />
                    </template>
                    {{ uploadingStatus[field.name] ? `${uploadProgress[field.name]}%` : '上传' }}
                  </a-button>
                </template>
              </a-upload>
            </div>
          </a-form-item>

          <!-- 文本输入框 -->
          <a-form-item v-else :field="field.name" :label="field.label">
            <a-input v-model="configModel[field.name]" :default-value="field.defaultValue"
              @change="updateConfig(field.name, $event)" />
          </a-form-item>
        </template>
      </template>
    </a-form>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue';
import type { FileItem } from '@arco-design/web-vue';

// 配置项字段类型
interface ConfigField {
  name: string;
  label: string;
  type: 'color' | 'number' | 'slider' | 'select' | 'switch' | 'text' | 'url' | 'color-list';
  defaultValue?: any;
  min?: number;
  max?: number;
  step?: number;
  options?: Array<{ label: string; value: any }>;
  condition?: (model: Record<string, any>) => boolean;
}

interface Props {
  componentType: string;
  config?: Record<string, any>;
}

const props = withDefaults(defineProps<Props>(), {
  config: () => ({})
});

const emit = defineEmits<{
  (e: 'update:config', value: Record<string, any>): void;
  (e: 'upload:file', fieldName: string, fileUrl: string): void;
}>();

// 组件配置模型
const configModel = ref<Record<string, any>>({});

// 上传状态
const uploadingStatus = ref<Record<string, boolean>>({});
const uploadProgress = ref<Record<string, number>>({});

// 处理文件上传成功
const handleUploadSuccess = (res: any, fieldName: string) => {
  // 处理API返回的格式，应为 { code: string, message: string, data: { image_url: string } }
  if (res.code === '0' && res.data && res.data.image_url) {
    const imageUrl = res.data.image_url;

    // 更新本地模型
    configModel.value[fieldName] = imageUrl;
    // 发出事件
    updateConfig(fieldName, imageUrl);
    emit('upload:file', fieldName, imageUrl);
  } else if (res.url) {
    // 兼容旧格式 { url: '文件URL' }
    configModel.value[fieldName] = res.url;
    updateConfig(fieldName, res.url);
    emit('upload:file', fieldName, res.url);
  }
  // 重置上传状态
  uploadingStatus.value[fieldName] = false;
  uploadProgress.value[fieldName] = 0;
};

// 处理上传进度
const handleUploadProgress = (file: FileItem, fieldName: string) => {
  uploadingStatus.value[fieldName] = true;
  uploadProgress.value[fieldName] = Math.round(file.percent || 0);
};

// 背景类型配置项
const configFieldsMap = computed((): Record<string, ConfigField[]> => {
  return {
    // 无背景
    'none': [],

    // 1.Aurora Background
    'aurora-background': [
      {
        name: 'radialGradient',
        label: '径向渐变',
        type: 'switch',
        defaultValue: true
      }
    ],

    // 2.Black Hole Background
    'black-hole-background': [
      {
        name: 'strokeColor',
        label: '线条颜色',
        type: 'color',
        defaultValue: '#737373'
      },
      {
        name: 'numberOfLines',
        label: '辐射线数量',
        type: 'slider',
        defaultValue: 50,
        min: 10,
        max: 100,
        step: 5
      },
      {
        name: 'numberOfDiscs',
        label: '同心圆数量',
        type: 'slider',
        defaultValue: 50,
        min: 10,
        max: 100,
        step: 5
      },
      {
        name: 'particleRGBColor',
        label: '粒子颜色',
        type: 'color',
        defaultValue: '#ffffff'
      }
    ],

    // 3.Bubbles Background
    'bubbles-background': [
      {
        name: 'blur',
        label: '模糊程度',
        type: 'slider',
        defaultValue: 0,
        min: 0,
        max: 20,
        step: 1
      },
      {
        name: 'bgColorTopWarm',
        label: '顶部暖色',
        type: 'color',
        defaultValue: '#39A7FF'
      },
      {
        name: 'bgColorBottomWarm',
        label: '底部暖色',
        type: 'color',
        defaultValue: '#AAD7D9'
      },
      {
        name: 'bgColorTopCool',
        label: '顶部冷色',
        type: 'color',
        defaultValue: '#EFAC35'
      },
      {
        name: 'bgColorBottomCool',
        label: '底部冷色',
        type: 'color',
        defaultValue: '#FFA04B'
      },
      {
        name: 'sphereColorTopWarm',
        label: '气泡顶部暖色',
        type: 'color',
        defaultValue: '#00A7FF'
      },
      {
        name: 'sphereColorBottomWarm',
        label: '气泡底部暖色',
        type: 'color',
        defaultValue: '#78EB7C'
      },
      {
        name: 'sphereColorTopCool',
        label: '气泡顶部冷色',
        type: 'color',
        defaultValue: '#FF7800'
      },
      {
        name: 'sphereColorBottomCool',
        label: '气泡底部冷色',
        type: 'color',
        defaultValue: '#EBAA00'
      },
      {
        name: 'sphereCount',
        label: '气泡数量',
        type: 'slider',
        min: 50,
        max: 500,
        step: 10,
        defaultValue: 250
      },
      {
        name: 'floatIntensity',
        label: '浮动强度',
        type: 'slider',
        min: 0.5,
        max: 5,
        step: 0.1,
        defaultValue: 2
      },
      {
        name: 'floatSpeed',
        label: '浮动速度',
        type: 'slider',
        min: 0.1,
        max: 1,
        step: 0.1,
        defaultValue: 0.3
      }
    ],

    // 4.Falling Stars Background
    'falling-stars-background': [
      {
        name: 'color',
        label: '星星颜色',
        type: 'color',
        defaultValue: '#FFF'
      },
      {
        name: 'count',
        label: '星星数量',
        type: 'slider',
        defaultValue: 50,
        min: 10,
        max: 150,
        step: 10
      }
    ],

    // 5.Flickering Grid
    'flickering-grid': [
      {
        name: 'squareSize',
        label: '方格尺寸',
        type: 'slider',
        defaultValue: 4,
        min: 2,
        max: 10,
        step: 1
      },
      {
        name: 'gridGap',
        label: '网格间距',
        type: 'slider',
        defaultValue: 6,
        min: 2,
        max: 12,
        step: 1
      },
      {
        name: 'flickerChance',
        label: '闪烁概率',
        type: 'slider',
        defaultValue: 0.3,
        min: 0.1,
        max: 0.9,
        step: 0.1
      },
      {
        name: 'color',
        label: '方格颜色',
        type: 'color',
        defaultValue: 'rgb(0, 0, 0)'
      },
      {
        name: 'maxOpacity',
        label: '最大不透明度',
        type: 'slider',
        defaultValue: 0.2,
        min: 0.1,
        max: 1,
        step: 0.1
      }
    ],

    // 图片背景
    'image-background': [
      {
        name: 'src',
        label: '背景图片',
        type: 'url',
        defaultValue: ''
      },
      {
        name: 'blur',
        label: '模糊程度',
        type: 'slider',
        defaultValue: 0,
        min: 0,
        max: 20,
        step: 1
      },
      {
        name: 'opacity',
        label: '不透明度',
        type: 'slider',
        defaultValue: 1,
        min: 0.1,
        max: 1,
        step: 0.1
      }
    ],

    // 6.Interactive Grid Pattern
    'interactive-grid-pattern': [
      {
        name: 'width',
        label: '方格宽度',
        type: 'slider',
        defaultValue: 40,
        min: 20,
        max: 100,
        step: 10
      },
      {
        name: 'height',
        label: '方格高度',
        type: 'slider',
        defaultValue: 40,
        min: 20,
        max: 100,
        step: 10
      },
      {
        name: 'horizontalSquares',
        label: '水平方格数',
        type: 'slider',
        defaultValue: 24,
        min: 8,
        max: 24,
        step: 2
      },
      {
        name: 'verticalSquares',
        label: '垂直方格数',
        type: 'slider',
        defaultValue: 24,
        min: 8,
        max: 24,
        step: 2
      },
      {
        name: 'gridColor',
        label: '网格颜色',
        type: 'color',
        defaultValue: '#cccccc'
      },
      {
        name: 'squareColor',
        label: '方格颜色',
        type: 'color',
        defaultValue: '#165dff'
      },
      {
        name: 'opacity',
        label: '初始透明度',
        type: 'slider',
        defaultValue: 0.15,
        min: 0,
        max: 0.5,
        step: 0.05
      }
    ],

    // 7.Lamp Effect
    'lamp-effect': [
      { name: 'intensity', label: '灯光强度', type: 'slider', min: 0.2, max: 1.5, step: 0.1, defaultValue: 0.7 },
      { name: 'color', label: '灯光颜色', type: 'color', defaultValue: '#00CCFF' }
    ],

    // 8.Liquid Background
    'liquid-background': [],

    // 9.Particle Whirlpool
    'particle-whirlpool': [
      {
        name: 'blur',
        label: '模糊程度',
        type: 'slider',
        defaultValue: 0,
        min: 0,
        max: 20,
        step: 1
      },
      {
        name: 'particleCount',
        label: '粒子数量',
        type: 'slider',
        defaultValue: 2000,
        min: 500,
        max: 2000,
        step: 100
      },
      {
        name: 'particleColor',
        label: '粒子颜色（增强）',
        type: 'color',
        defaultValue: '#0099ff'
      },
      {
        name: 'isRainbow',
        label: '彩虹模式（增强）',
        type: 'switch',
        defaultValue: false
      }
    ],

    // 19.Wavy Background
    'wavy-background': [
      {
        name: 'colors',
        label: '波浪颜色',
        type: 'color-list',
        defaultValue: ['#38bdf8', '#818cf8', '#c084fc', '#e879f9', '#22d3ee']
      },
      {
        name: 'waveWidth',
        label: '波浪宽度',
        type: 'slider',
        defaultValue: 50,
        min: 10,
        max: 100,
        step: 5
      },
      {
        name: 'backgroundFill',
        label: '背景颜色',
        type: 'color',
        defaultValue: 'black'
      },
      {
        name: 'blur',
        label: '模糊效果',
        type: 'slider',
        defaultValue: 10,
        min: 0,
        max: 20,
        step: 1
      },
      {
        name: 'speed',
        label: '速度',
        type: 'select',
        defaultValue: 'fast',
        options: [
          { label: '慢', value: 'slow' },
          { label: '快', value: 'fast' }
        ]
      },
      {
        name: 'waveOpacity',
        label: '波浪不透明度',
        type: 'slider',
        defaultValue: 0.5,
        min: 0.1,
        max: 1.0,
        step: 0.1
      }
    ],

    // 移除snowfall-background配置项或添加占位符
    'snowfall-background': [],

    // 添加粒子背景配置项
    'particles-background': [
      {
        name: 'color',
        label: '粒子颜色',
        type: 'color',
        defaultValue: '#FFF'
      },
      {
        name: 'quantity',
        label: '粒子数量',
        type: 'slider',
        defaultValue: 100,
        min: 10,
        max: 300,
        step: 10
      },
      {
        name: 'staticity',
        label: '静态程度',
        type: 'slider',
        defaultValue: 50,
        min: 0,
        max: 100,
        step: 5
      },
      {
        name: 'ease',
        label: '缓动程度',
        type: 'slider',
        defaultValue: 50,
        min: 0,
        max: 100,
        step: 5
      }
    ],

    // 添加图案背景配置项
    'pattern-background': [
      {
        name: 'animate',
        label: '动画效果',
        type: 'switch',
        defaultValue: false
      },
      {
        name: 'direction',
        label: '方向',
        type: 'select',
        options: [
          { label: '顶部', value: 'top' },
          { label: '底部', value: 'bottom' },
          { label: '左侧', value: 'left' },
          { label: '右侧', value: 'right' }
        ],
        defaultValue: 'top'
      },
      {
        name: 'variant',
        label: '变体样式',
        type: 'select',
        options: [
          { label: '网格', value: 'grid' },
          { label: '点阵', value: 'dot' },
          { label: '大点阵', value: 'big-dot' }
        ],
        defaultValue: 'grid'
      },
      {
        name: 'size',
        label: '大小',
        type: 'select',
        options: [
          { label: '小', value: 'sm' },
          { label: '中', value: 'md' },
          { label: '大', value: 'lg' }
        ],
        defaultValue: 'md'
      },
      {
        name: 'mask',
        label: '遮罩形状',
        type: 'select',
        options: [
          { label: '椭圆', value: 'ellipse' },
          { label: '矩形', value: 'rect' },
          { label: '无', value: 'none' }
        ],
        defaultValue: 'ellipse'
      },
      {
        name: 'speed',
        label: '动画速度',
        type: 'slider',
        defaultValue: 10000,
        min: 5000,
        max: 20000,
        step: 1000
      }
    ],

    // 添加水波纹配置项
    'ripple': [
      {
        name: 'baseCircleSize',
        label: '基础圆大小',
        type: 'slider',
        defaultValue: 210,
        min: 100,
        max: 500,
        step: 10
      },
      {
        name: 'baseCircleOpacity',
        label: '基础圆不透明度',
        type: 'slider',
        defaultValue: 0.24,
        min: 0.1,
        max: 0.5,
        step: 0.01
      },
      {
        name: 'circleOpacityDowngradeRatio',
        label: '圆透明度降级比率',
        type: 'slider',
        defaultValue: 0.03,
        min: 0.01,
        max: 0.1,
        step: 0.01
      },
      {
        name: 'waveSpeed',
        label: '波浪速度',
        type: 'slider',
        defaultValue: 80,
        min: 20,
        max: 150,
        step: 10
      },
      {
        name: 'spaceBetweenCircle',
        label: '圆间距',
        type: 'slider',
        defaultValue: 70,
        min: 30,
        max: 150,
        step: 10
      },
      {
        name: 'numberOfCircles',
        label: '圆圈数量',
        type: 'slider',
        defaultValue: 7,
        min: 3,
        max: 15,
        step: 1
      },
      {
        name: 'color',
        label: '颜色类型',
        type: 'select',
        options: [
          { label: '主色调', value: 'primary' },
          { label: '自定义', value: 'custom' }
        ],
        defaultValue: 'primary'
      },
      {
        name: 'customColor',
        label: '自定义颜色',
        type: 'color',
        defaultValue: '#0099ff',
        condition: (model: Record<string, any>) => model.color === 'custom'
      }
    ],

    // 添加闪光粒子配置项
    'sparkles': [
      {
        name: 'background',
        label: '背景色',
        type: 'color',
        defaultValue: '#0d47a1'
      },
      {
        name: 'particleColor',
        label: '粒子颜色',
        type: 'color',
        defaultValue: '#ffffff'
      },
      {
        name: 'minSize',
        label: '最小粒子大小',
        type: 'slider',
        defaultValue: 1,
        min: 0.5,
        max: 5,
        step: 0.5
      },
      {
        name: 'maxSize',
        label: '最大粒子大小',
        type: 'slider',
        defaultValue: 3,
        min: 1,
        max: 10,
        step: 0.5
      },
      {
        name: 'speed',
        label: '速度',
        type: 'slider',
        defaultValue: 4,
        min: 1,
        max: 10,
        step: 1
      },
      {
        name: 'particleDensity',
        label: '粒子密度',
        type: 'slider',
        defaultValue: 120,
        min: 50,
        max: 300,
        step: 10
      }
    ],

    // 添加俄罗斯方块配置项
    'tetris': [
      {
        name: 'base',
        label: '基础大小',
        type: 'slider',
        defaultValue: 10,
        min: 5,
        max: 20,
        step: 1
      },
      {
        name: 'square-color',
        label: '方块颜色',
        type: 'color',
        defaultValue: '#165dff'
      }
    ],

    // 添加旋涡背景配置项
    'vortex-background': [
      {
        name: 'background',
        label: '背景色',
        type: 'color',
        defaultValue: '#000'
      },
      {
        name: 'layers',
        label: '图层数',
        type: 'slider',
        defaultValue: 6,
        min: 3,
        max: 12,
        step: 1
      },
      {
        name: 'rotationSpeed',
        label: '旋转速度',
        type: 'slider',
        defaultValue: 0.005,
        min: 0.001,
        max: 0.01,
        step: 0.001
      },
      {
        name: 'colors',
        label: '颜色列表',
        type: 'color-list',
        defaultValue: ['#ff0055', '#0099ff', '#22cc88', '#ffaa00', '#9900ff', '#ff0088']
      }
    ],

    // 添加扭曲背景配置项
    'warp-background': [
      {
        name: 'gridColor',
        label: '网格颜色',
        type: 'color',
        defaultValue: 'rgba(100, 100, 100, 0.3)'
      },
      {
        name: 'perspective',
        label: '透视度',
        type: 'slider',
        defaultValue: 1200,
        min: 800,
        max: 2000,
        step: 100
      },
      {
        name: 'beamSize',
        label: '光束大小',
        type: 'slider',
        defaultValue: 25,
        min: 10,
        max: 50,
        step: 5
      }
    ],
  };
});

// 当前组件的配置字段
const configFields = computed(() => {
  return configFieldsMap.value[props.componentType as keyof typeof configFieldsMap.value] || [];
});

// 获取颜色列表
const getColorList = (fieldName: string): string[] => {
  if (!configModel.value[fieldName]) {
    configModel.value[fieldName] = [];
  }
  return configModel.value[fieldName];
};

// 添加颜色到列表
const addColorToList = (fieldName: string) => {
  if (!Array.isArray(configModel.value[fieldName])) {
    configModel.value[fieldName] = [];
  }
  configModel.value[fieldName].push('#ffffff');
  updateConfig(fieldName, configModel.value[fieldName]);
};

// 更新列表中的颜色
const updateColorInList = (fieldName: string, index: number, color: string) => {
  if (Array.isArray(configModel.value[fieldName]) && index >= 0 && index < configModel.value[fieldName].length) {
    configModel.value[fieldName][index] = color;
    updateConfig(fieldName, [...configModel.value[fieldName]]);
  }
};

// 从列表中移除颜色
const removeColorFromList = (fieldName: string, index: number) => {
  if (Array.isArray(configModel.value[fieldName]) && index >= 0 && index < configModel.value[fieldName].length) {
    configModel.value[fieldName].splice(index, 1);
    // 确保至少有一个颜色
    if (configModel.value[fieldName].length === 0) {
      configModel.value[fieldName].push('#ffffff');
    }
    updateConfig(fieldName, [...configModel.value[fieldName]]);
  }
};

// 更新配置并触发事件
const updateConfig = (field: string, value: any) => {
  // 特殊处理particleRGBColor
  if (field === 'particleRGBColor') {
    const rgb = hexToRgb(value);
    if (rgb) {
      configModel.value[field] = [rgb.r, rgb.g, rgb.b];
    }
  }
  // 特殊处理colors数组
  else if (field === 'colors' && !Array.isArray(value) && typeof value === 'string') {
    const colorArray = value.split(',').map((color: string) => color.trim());
    configModel.value[field] = colorArray;
  }
  else {
    configModel.value[field] = value;
  }
  emit('update:config', { ...configModel.value });
};

// 辅助函数：转换Hex颜色为RGB
function hexToRgb(hex: string) {
  // 移除#前缀
  hex = hex.replace(/^#/, '');

  // 处理缩写形式
  if (hex.length === 3) {
    hex = hex[0] + hex[0] + hex[1] + hex[1] + hex[2] + hex[2];
  }

  const bigint = parseInt(hex, 16);
  const r = (bigint >> 16) & 255;
  const g = (bigint >> 8) & 255;
  const b = bigint & 255;

  return { r, g, b };
}

// 辅助函数：转换RGB为Hex
function rgbToHex(r: number, g: number, b: number) {
  return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
}

// 初始化配置模型
const initConfigModel = () => {
  const newModel: Record<string, any> = {};
  configFields.value.forEach(field => {
    // 特殊处理RGB数组转为Hex颜色
    if (field.name === 'particleRGBColor' && Array.isArray(props.config[field.name])) {
      const [r, g, b] = props.config[field.name];
      newModel[field.name] = rgbToHex(r, g, b);
    }
    // 处理colors字符串转数组
    else if (field.name === 'colors') {
      if (typeof props.config[field.name] === 'string') {
        newModel[field.name] = props.config[field.name].split(',').map((c: string) => c.trim());
      } else if (Array.isArray(props.config[field.name])) {
        newModel[field.name] = [...props.config[field.name]];
      } else {
        newModel[field.name] = field.defaultValue || [];
      }
    }
    // 如果props.config中有相应字段就使用它，否则使用默认值
    else {
      newModel[field.name] = props.config[field.name] !== undefined
        ? props.config[field.name]
        : field.defaultValue;
    }
  });
  configModel.value = newModel;
};

// 监听组件类型变化
watch(() => props.componentType, () => {
  initConfigModel();
}, { immediate: true });

// 监听外部配置变化
watch(() => props.config, () => {
  initConfigModel();
}, { deep: true });

onMounted(() => {
  initConfigModel();
});
</script>

<style scoped>
.bg-component-config-panel {
  padding: 12px;
}
</style>
