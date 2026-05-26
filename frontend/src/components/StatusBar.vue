<script setup>
import { ref, watch, onUnmounted } from 'vue'

const props = defineProps({
  status: {
    type: String,
    default: '准备就绪'
  },
  processing: {
    type: Boolean,
    default: false
  }
})

const progressPercent = ref(0)
let timer = null

watch(() => props.processing, (newVal) => {
  if (newVal) {
    progressPercent.value = 5
    // Simulate progress starting fast and slowing down near 95%
    if (timer) clearInterval(timer)
    timer = setInterval(() => {
      if (progressPercent.value < 60) {
        progressPercent.value += Math.floor(Math.random() * 15) + 5
      } else if (progressPercent.value < 85) {
        progressPercent.value += Math.floor(Math.random() * 5) + 1
      } else if (progressPercent.value < 95) {
        progressPercent.value += 1
      }
    }, 400)
  } else {
    if (timer) {
      clearInterval(timer)
      timer = null
    }
    progressPercent.value = 100
    // Fade out or reset after some time
    setTimeout(() => {
      if (!props.processing) {
        progressPercent.value = 0
      }
    }, 1500)
  }
}, { immediate: true })

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <footer class="status-bar">
    <div class="status-left">
      <span class="status-icon">✓</span>
      <span class="status-message">{{ status }}</span>
    </div>

    <div class="status-right" v-if="processing || progressPercent === 100">
      <span class="progress-label">处理进度</span>
      <div class="progress-bar-container">
        <div class="progress-bar-fill" :style="{ width: `${progressPercent}%` }"></div>
      </div>
      <span class="progress-percentage">{{ progressPercent }}%</span>
    </div>
    <div class="status-right" v-else>
      <span class="status-tag">就绪</span>
    </div>
  </footer>
</template>
