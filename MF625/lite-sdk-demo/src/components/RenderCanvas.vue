<template>
  <div class="render-canvas" id="sdk-container">
    <!-- 未Init -->
    <div v-if="!initialized && !initializing" class="placeholder">
      <span class="sketch-label">[ 渲染区域 ]</span>
      <span class="hint">// 16:9 canvas // 请先完成Init</span>
    </div>

    <!-- Init中 -->
    <div v-if="initializing" class="loading-overlay">
      <div class="loading-content">
        <span class="sketch-label">> 正在Init...</span>
        <div class="progress-bar">
          <div class="progress-fill" :style="{ width: downloadProgress + '%' }"></div>
        </div>
        <span class="hint">{{ downloadProgress }}%</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  initialized: boolean
  initializing: boolean
  downloadProgress: number
}>()
</script>
