<template>
  <div ref="whirlpoolCanvasContainerRef" :class="cn('relative w-full h-full', props.class)">
    <canvas ref="whirlpoolCanvasRef" class="size-full"></canvas>
    <div :style="{
      '--bubbles-blur': `${blur}px`,
    }" class="absolute inset-0 backdrop-blur-[--bubbles-blur]"></div>

    <div class="absolute inset-0">
    <slot />
    </div>
  </div>
</template>

<script lang="ts" setup>
import {
  Vector3,
  MathUtils,
  AmbientLight,
  BoxGeometry,
  InstancedMesh,
  PointLight,
  WebGLRenderer,
  Scene,
  Object3D,
  Vector2,
  PerspectiveCamera,
  Raycaster,
  Plane,
  MeshBasicMaterial,
  InstancedBufferAttribute,
  Color,
} from "three";
import { onMounted, onUnmounted, ref, watch } from "vue";

import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { cn } from "@/lib/utils";

const { randFloat: rnd, randFloatSpread: rndFS } = MathUtils;

type Instance = {
  position: Vector3;
  scale: number;
  scaleZ: number;
  velocity: Vector3;
  attraction: number;
  vLimit: number;
};

const props = defineProps({
  particleCount: {
    type: Number,
    default: 2000,
  },
  class: {
    type: String,
    default: "",
  },
  blur: {
    type: Number,
    default: 0,
  },
  particleColor: {
    type: String,
    default: '',
  },
  isRainbow: {
    type: Boolean,
    default: false,
  }
});

const instances: Instance[] = [];
const target = new Vector3();
const dummyO = new Object3D();
const dummyV = new Vector3();
const pointer = new Vector2();

const light = new PointLight(0x0060ff, 0.5);
const raycaster = new Raycaster();

let renderer: WebGLRenderer;
let scene: Scene;
let camera: PerspectiveCamera;
let imesh: InstancedMesh;
let controls: OrbitControls;
let effectComposer: EffectComposer;

const whirlpoolCanvasContainerRef = ref<HTMLDivElement>();
const whirlpoolCanvasRef = ref<HTMLCanvasElement>();

loadParticleInstances();

function loadParticleInstances() {
  // 清空实例数组，以便可以重新加载
  instances.length = 0;

  for (let i = 0; i < props.particleCount; i++) {
    instances.push({
      position: new Vector3(rndFS(200), rndFS(200), rndFS(200)),
      scale: rnd(0.2, 1),
      scaleZ: rnd(0.1, 1),
      velocity: new Vector3(rndFS(2), rndFS(2), rndFS(2)),
      attraction: 0.03 + rnd(-0.01, 0.01),
      vLimit: 1.2 + rnd(-0.1, 0.1),
    });
  }
}

function setupScene() {
  if (!whirlpoolCanvasRef.value) {
    throw new Error("Canvas not initialized");
  }

  const width = whirlpoolCanvasRef.value.clientWidth;
  const height = whirlpoolCanvasRef.value.clientHeight;

  // 设置渲染器
  renderer = new WebGLRenderer({
    canvas: whirlpoolCanvasRef.value,
    antialias: true,
    alpha: true,
  });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.autoClear = false;

  // 相机
  camera = new PerspectiveCamera(75, width / height, 0.1, 1000);
  camera.position.set(0, 0, 200);
  camera.updateProjectionMatrix();

  // 灯光
  const ambientLight = new AmbientLight(0x404040);
  const pointLight1 = new PointLight(0xff6000);

  const pointLight2 = new PointLight(0xff6000, 0.5);
  pointLight2.position.set(100, 0, 0);

  const pointLight3 = new PointLight(0x0000ff, 0.5);
  pointLight3.position.set(-100, 0, 0);

  // 几何体和材质
  const boxGeometry = new BoxGeometry(2, 2, 10);
  const standardMaterial = new MeshBasicMaterial({
    transparent: true,
    opacity: 0.9,
  });

  // 实例化网格
  imesh = new InstancedMesh(boxGeometry, standardMaterial, props.particleCount);

  // 创建场景并添加对象
  scene = new Scene();
  scene.add(ambientLight);
  scene.add(pointLight1);
  scene.add(light);
  scene.add(pointLight2);
  scene.add(pointLight3);
  scene.add(imesh);

  // 轨道控制
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.enableZoom = false;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 0.5;

  // 后期效果
  effectComposer = new EffectComposer(renderer);
  effectComposer.setSize(width, height);
  effectComposer.addPass(new RenderPass(scene, camera));

  // 辉光效果 - 增强参数
  const unrealBloomPass = new UnrealBloomPass(
    new Vector2(width, height), // 分辨率
    2.5,                        // 强度 (原来1.5)
    0.5,                        // 半径 (原来0.4)
    0.9                         // 阈值 (原来0.85)
  );
  effectComposer.addPass(unrealBloomPass);
}

function init() {
  // 设置粒子实例的初始位置和缩放
  for (let i = 0; i < props.particleCount; i++) {
    const { position, scale, scaleZ } = instances[i];
    dummyO.position.copy(position);
    dummyO.scale.set(scale, scale, scaleZ);
    dummyO.updateMatrix();
    imesh.setMatrixAt(i, dummyO.matrix);
  }

  // 设置粒子颜色
  const colors = new Float32Array(props.particleCount * 3); // 每个颜色都是RGB三元组

  // 解析自定义颜色
  let customColor: Color | null = null;
  if (props.particleColor && props.particleColor.trim() !== '') {
    try {
      customColor = new Color(props.particleColor);
      console.log('使用自定义颜色:', props.particleColor, customColor);
    } catch (e) {
      console.warn('无效的粒子颜色:', props.particleColor);
    }
}

  // 彩虹色预设 - 更丰富的彩虹色
  const rainbowColors = [
    new Color(0xff0000), // 红
    new Color(0xff7f00), // 橙
    new Color(0xffff00), // 黄
    new Color(0x00ff00), // 绿
    new Color(0x0000ff), // 蓝
    new Color(0x4b0082), // 靛
    new Color(0x9400d3),  // 紫
    new Color(0xff1493), // 粉红
    new Color(0x00ffff), // 青
    new Color(0xffd700)  // 金
  ];

  console.log('彩虹模式:', props.isRainbow);

  for (let i = 0; i < props.particleCount; i++) {
    if (props.isRainbow) {
      // 彩虹色模式 - 随机选择彩虹色或生成随机颜色
      if (Math.random() > 0.3) {
        // 使用彩虹预设颜色
        const color = rainbowColors[Math.floor(Math.random() * rainbowColors.length)];
        colors[i * 3] = color.r;
        colors[i * 3 + 1] = color.g;
        colors[i * 3 + 2] = color.b;
      } else {
        // 完全随机颜色 - 但保证亮度足够高
        colors[i * 3] = 0.3 + Math.random() * 0.7;      // R
        colors[i * 3 + 1] = 0.3 + Math.random() * 0.7;  // G
        colors[i * 3 + 2] = 0.3 + Math.random() * 0.7;  // B
      }
    } else if (customColor) {
      // 使用自定义颜色，但添加微小随机变化以增加视觉效果
      colors[i * 3] = customColor.r + (Math.random() - 0.5) * 0.15;
      colors[i * 3 + 1] = customColor.g + (Math.random() - 0.5) * 0.15;
      colors[i * 3 + 2] = customColor.b + (Math.random() - 0.5) * 0.15;
    } else {
      // 默认蓝色系渐变 - 略微提高饱和度
      colors[i * 3] = rnd(0, 0.2);         // R - 较低值使颜色偏向蓝色
      colors[i * 3 + 1] = rnd(0.2, 0.6);   // G - 中等值让蓝色有些变化
      colors[i * 3 + 2] = rnd(0.7, 1.0);   // B - 较高值确保是蓝色调
    }
  }

  imesh.instanceColor = new InstancedBufferAttribute(colors, 3); // 将颜色添加为属性
  imesh.instanceMatrix.needsUpdate = true;
}

function animate() {
  requestAnimationFrame(animate);

  if (!scene || !camera || !effectComposer) return;

  // 更新控制器
  controls.update();

  // 更新灯光位置
  light.position.copy(target);

  // 更新每个粒子实例
  for (let i = 0; i < props.particleCount; i++) {
    const { position, scale, scaleZ, velocity, attraction, vLimit } = instances[i];

    // 计算吸引力方向
    dummyV.copy(target).sub(position).normalize().multiplyScalar(attraction);

    // 更新速度和位置
    velocity.add(dummyV).clampScalar(-vLimit, vLimit);
    position.add(velocity);

    // 更新变换矩阵
    dummyO.position.copy(position);
    dummyO.scale.set(scale, scale, scaleZ);
    dummyO.lookAt(dummyV.copy(position).add(velocity));
    dummyO.updateMatrix();
    imesh.setMatrixAt(i, dummyO.matrix);
  }

  // 标记实例矩阵需要更新
  imesh.instanceMatrix.needsUpdate = true;

  // 渲染场景
  effectComposer.render();
}

onMounted(() => {
  setupScene();
  init();
  animate();

  // 添加事件监听
  whirlpoolCanvasContainerRef.value?.addEventListener("mousemove", onPointerMove);
  whirlpoolCanvasContainerRef.value?.addEventListener("touchmove", onPointerMove);
  window.addEventListener("resize", onWindowResize);
});

// 监听属性变化
watch(() => [props.particleCount, props.particleColor, props.isRainbow], () => {
  console.log('粒子属性变化，重新初始化', {
    count: props.particleCount,
    color: props.particleColor,
    isRainbow: props.isRainbow
  });

  if (imesh) {
    // 如果粒子数量改变，需要重新创建网格
    if (imesh.count !== props.particleCount) {
      // 先清理旧资源
      imesh.geometry.dispose();
      if (imesh.material instanceof MeshBasicMaterial) {
        imesh.material.dispose();
      } else if (Array.isArray(imesh.material)) {
        imesh.material.forEach(mat => mat.dispose());
      }
      scene.remove(imesh);

      // 重新创建网格
      const boxGeometry = new BoxGeometry(2, 2, 10);
      const standardMaterial = new MeshBasicMaterial({
        transparent: true,
        opacity: 0.9,
      });
      imesh = new InstancedMesh(boxGeometry, standardMaterial, props.particleCount);
      scene.add(imesh);
    }

    // 重新加载粒子实例
    loadParticleInstances();
    // 重新初始化
    init();
  }
}, { deep: true });

function onPointerMove(event: MouseEvent | TouchEvent) {
  if (!renderer || !camera) return;

  let clientX: number;
  let clientY: number;

  // 检查是否是触摸事件
  if (event instanceof TouchEvent) {
    clientX = event.touches[0].clientX;
    clientY = event.touches[0].clientY;
  } else {
    clientX = (event as MouseEvent).clientX;
    clientY = (event as MouseEvent).clientY;
  }

  const rect = whirlpoolCanvasContainerRef.value!.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;

  // 检查指针是否在画布范围内
  if (x >= 0 && x <= rect.width && y >= 0 && y <= rect.height) {
    // 指针在画布范围内
    pointer.x = (x / rect.width) * 2 - 1;
    pointer.y = -(y / rect.height) * 2 + 1;

    // 更新3D空间中的目标位置
    raycaster.setFromCamera(pointer, camera);
    const planeZ = new Plane(new Vector3(0, 0, 1), 0);
    const point = new Vector3();
    raycaster.ray.intersectPlane(planeZ, point);
    target.copy(point);
  } else {
    // 指针在画布范围外
    // 将目标设置为画布中心
    target.set(0, 0, 0);
  }
}

function onWindowResize() {
  if (!whirlpoolCanvasRef.value || !renderer || !camera || !effectComposer) return;

  const width = whirlpoolCanvasContainerRef.value!.clientWidth;
  const height = whirlpoolCanvasContainerRef.value!.clientHeight;

  // 更新相机
  camera.aspect = width / height;
  camera.updateProjectionMatrix();

  // 更新渲染器大小
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

  // 更新效果合成器大小
  effectComposer.setSize(width, height);
}

onUnmounted(() => {
  // 移除事件监听
  whirlpoolCanvasContainerRef.value?.removeEventListener("mousemove", onPointerMove);
  whirlpoolCanvasContainerRef.value?.removeEventListener("touchmove", onPointerMove);
  window.removeEventListener("resize", onWindowResize);

  // 释放资源
  if (renderer) {
    renderer.dispose();
  }

  if (imesh) {
    imesh.geometry.dispose();
    if (imesh.material instanceof MeshBasicMaterial) {
      imesh.material.dispose();
    } else if (Array.isArray(imesh.material)) {
      imesh.material.forEach(mat => mat.dispose());
    }
  }

  if (scene) {
    scene.clear();
  }
});
</script>