<script setup>
import { onMounted, watch, ref } from 'vue'
import { storeToRefs } from 'pinia'

import { waitForApi } from './api'
import HeaderBar from './components/HeaderBar.vue'
import LogPanel from './components/LogPanel.vue'
import PreviewTable from './components/PreviewTable.vue'
import StatusBar from './components/StatusBar.vue'
import ToastNotification from './components/ToastNotification.vue'
import ValidationCard from './components/ValidationCard.vue'
import WorkPanel from './components/WorkPanel.vue'
import { useAppStore } from './stores/app'

const store = useAppStore()
const {
  allSheets,
  analyzableSheets,
  filePath,
  interval,
  normalizedPath,
  outputHint,
  preview,
  processing,
  quality,
  selectedSheet,
  status,
  step,
  summary,
  toast,
  logs,
} = storeToRefs(store)

const { canAnalyze, completionRate } = storeToRefs(store)

const updateTime = ref('')
const onlyShowMissing = ref(false)

function setDroppedFile(path) {
  store.setFilePath(path)
  store.updateOutputHint()
}

function formatArea(area) {
  if (!area) return '0.00'
  return Number(area).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatPriceRange(min, max) {
  if (min === undefined || max === undefined) return '0 - 0'
  return `${min} - ${max}`
}

function locateMissing() {
  onlyShowMissing.value = true
  const el = document.querySelector('.preview-panel')
  if (el) {
    el.scrollIntoView({ behavior: 'smooth' })
  }
}

window.addEventListener('pywebview-event', (event) => {
  const { type, ...payload } = event.detail || {}
  store.handleBackendEvent(type, payload)
})

watch(selectedSheet, () => {
  store.refreshAfterSheetChange()
})

watch([summary, quality], () => {
  if (!summary.value) {
    updateTime.value = ''
    return
  }
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  updateTime.value = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}, { immediate: true })

onMounted(async () => {
  // Prevent browser window from navigating away if user drops a file outside the dropzone area
  window.addEventListener('dragover', (e) => e.preventDefault(), false)
  window.addEventListener('drop', (e) => e.preventDefault(), false)

  // Prevent browser context menu (right click menu) to look like native desktop app
  window.addEventListener('contextmenu', (e) => e.preventDefault(), false)

  const api = await waitForApi()
  store.bindApi(api)
  await store.loadSettings()
  api.preload?.()
})
</script>

<template>
  <main class="app-shell">
    <HeaderBar :step="step" />

    <section class="workspace">
      <!-- WorkPanel containing upload card and configuration -->
      <WorkPanel
        v-model:all-sheets="allSheets"
        v-model:interval="interval"
        :file-path="filePath"
        :output-hint="outputHint"
        :disabled="processing"
        :normalized-path="normalizedPath"
        :processing="processing"
        :step="step"
        @choose-file="store.chooseFile"
        @choose-output-folder="store.chooseOutputFolder"
        @file-drop="setDroppedFile"
        @normalize="store.normalize"
        @open-result="store.openResult"
        @open-folder="store.openFolder"
      />

      <!-- Quality Validation Card with animated SVG ring -->
      <ValidationCard
        :quality="quality"
        :rate="completionRate"
        :disabled="processing || !selectedSheet"
        :can-analyze="canAnalyze"
        :processing="processing"
        @refresh-quality="store.refreshQuality"
        @analyze="store.analyze"
        @locate-missing="locateMissing"
      />

      <!-- PreviewTable with integrated sheet picker and collapsible toggle -->
      <PreviewTable
        v-model:selected-sheet="selectedSheet"
        v-model:only-show-missing="onlyShowMissing"
        :preview="preview"
        :sheets="analyzableSheets"
        :disabled="processing"
        @refresh-sheets="store.refreshSheets"
      />

      <aside class="side-stack">
        <!-- High-fidelity 2x2 Analysis Summary Panel -->
        <section class="panel summary-panel">
          <div class="panel-heading">
            <h2>分析摘要</h2>
          </div>
          <div class="summary-cards-grid">
            <!-- Card 1: Total Units -->
            <div class="summary-card text-emerald">
              <div class="card-icon-wrapper bg-emerald-light">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="2" y="10" width="10" height="12" rx="2" />
                  <rect x="12" y="2" width="10" height="20" rx="2" />
                  <path d="M6 14h2M6 18h2M16 6h2M16 10h2M16 14h2M16 18h2" />
                </svg>
              </div>
              <div class="card-info">
                <span class="card-label">总套数</span>
                <strong class="card-value">{{ summary?.total_units || 0 }} <small>套</small></strong>
              </div>
            </div>

            <!-- Card 2: Total Area -->
            <div class="summary-card text-blue">
              <div class="card-icon-wrapper bg-blue-light">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M21.3 8.11l-3.41-3.41a2 2 0 0 0-2.82 0L3.5 16.27a2 2 0 0 0 0 2.82l3.41 3.41a2 2 0 0 0 2.82 0L21.3 10.93a2 2 0 0 0 0-2.82z"/>
                  <path d="M8.5 12.5l2-2M11.5 15.5l2-2M14.5 18.5l2-2M6.5 14.5l1.5-1.5M9.5 17.5l1.5-1.5M12.5 20.5l1.5-1.5"/>
                </svg>
              </div>
              <div class="card-info">
                <span class="card-label">总面积</span>
                <strong class="card-value">{{ formatArea(summary?.total_area) }} <small>㎡</small></strong>
              </div>
            </div>

            <!-- Card 3: Price Range -->
            <div class="summary-card text-orange">
              <div class="card-icon-wrapper bg-orange-light">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/>
                  <line x1="7" y1="7" x2="7.01" y2="7" stroke-width="3" />
                </svg>
              </div>
              <div class="card-info">
                <span class="card-label">总价区间</span>
                <strong class="card-value">{{ formatPriceRange(summary?.min_price, summary?.max_price) }} <small>万元</small></strong>
              </div>
            </div>

            <!-- Card 4: Missing Unit Types -->
            <div class="summary-card text-red">
              <div class="card-icon-wrapper bg-red-light">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                  <line x1="12" y1="9" x2="12" y2="13"/>
                  <line x1="12" y1="17" x2="12.01" y2="17"/>
                </svg>
              </div>
              <div class="card-info">
                <span class="card-label">缺失户型</span>
                <strong class="card-value">{{ quality?.missing || 0 }} <small>套</small></strong>
              </div>
            </div>
          </div>

          <div class="summary-footer">
            <span class="footer-param">总价配置区间: {{ interval }}-{{ summary?.max_price || 2000 }} 万元</span>
            <span class="footer-time" v-if="updateTime">数据更新时间: {{ updateTime }}</span>
          </div>
        </section>

        <!-- Operation Log list panel -->
        <LogPanel :logs="logs" @clear-logs="store.logs = []" />
      </aside>
    </section>

    <!-- Bottom Status Bar with preparation status and progress indicator -->
    <StatusBar :status="status" :processing="processing" />
    <ToastNotification :toast="toast" />
  </main>
</template>
