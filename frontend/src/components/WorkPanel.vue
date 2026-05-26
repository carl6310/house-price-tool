<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  filePath: {
    type: String,
    default: ''
  },
  outputHint: {
    type: String,
    default: 'outputs'
  },
  allSheets: {
    type: Boolean,
    default: true
  },
  interval: {
    type: String,
    default: '50'
  },
  disabled: {
    type: Boolean,
    default: false
  },
  normalizedPath: {
    type: String,
    default: ''
  },
  processing: {
    type: Boolean,
    default: false
  },
  step: {
    type: String,
    default: ''
  }
})

const emit = defineEmits([
  'choose-file',
  'file-drop',
  'update:allSheets',
  'update:interval',
  'normalize',
  'open-result',
  'open-folder',
  'choose-output-folder'
])

const isDragging = ref(false)
let dragDepth = 0

const fileName = computed(() => {
  if (!props.filePath) return ''
  return props.filePath.split(/[/\\]/).pop()
})

function onDragEnter(e) {
  dragDepth++
  if (dragDepth === 1) {
    isDragging.value = true
  }
}

function onDragLeave(e) {
  dragDepth--
  if (dragDepth === 0) {
    isDragging.value = false
  }
}

function onDrop(event) {
  dragDepth = 0
  isDragging.value = false
  const file = event.dataTransfer?.files?.[0]
  const path = file?.path || file?.name || ''
  if (path) {
    emit('file-drop', path)
  }
}
</script>

<template>
  <section class="panel work-panel">
    <div class="panel-heading">
      <div>
        <h2>导入与整理</h2>
      </div>
      <div class="output-directory-info">
        <span class="output-label">输出目录：</span>
        <span class="output-path" :title="outputHint">{{ outputHint }}</span>
        <button class="text-link-btn" type="button" :disabled="disabled" @click="$emit('choose-output-folder')">
          更改目录
        </button>
      </div>
    </div>

    <!-- Drop Zone area matching the mockup -->
    <div
      :class="['drop-zone', { 'is-dragging': isDragging, 'has-file': filePath }]"
      @dragenter.prevent="onDragEnter"
      @dragover.prevent
      @dragleave.prevent="onDragLeave"
      @drop.prevent="onDrop"
      @click="$emit('choose-file')"
    >
      <template v-if="filePath">
        <div class="file-card-content">
          <!-- Premium Layered Excel Icon -->
          <div class="excel-icon-wrapper">
            <svg viewBox="0 0 64 64" width="56" height="56" fill="none">
              <defs>
                <linearGradient id="excelGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stop-color="#107c41" />
                  <stop offset="100%" stop-color="#0b592e" />
                </linearGradient>
              </defs>
              <!-- Main Card Shadowed -->
              <rect x="10" y="8" width="44" height="48" rx="8" fill="url(#excelGrad)" />
              <path d="M46 8h8v8h-8V8z" fill="#ffffff" opacity="0.18" />
              <!-- Mini sheets mockup -->
              <rect x="16" y="24" width="10" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <rect x="29" y="24" width="19" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <rect x="16" y="32" width="10" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <rect x="29" y="32" width="19" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <rect x="16" y="40" width="10" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <rect x="29" y="40" width="19" height="5" rx="1" fill="#ffffff" opacity="0.25" />
              <!-- Accent card for X -->
              <rect x="13" y="13" width="16" height="16" rx="3" fill="#ffffff" />
              <path d="M17 17l8 8M25 17l-8 8" stroke="#107c41" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </div>

          <div class="file-details">
            <span class="filename-title">{{ fileName }}</span>
            <span class="full-path-label">{{ filePath }}</span>
            <div class="file-badge-actions">
              <span class="selected-badge">
                <svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
                已选择
              </span>
              <template v-if="normalizedPath">
                <button class="open-file-btn" type="button" @click.stop="$emit('open-result')">
                  <svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" class="btn-icon-tiny">
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14L21 3"/>
                  </svg>
                  打开整理表
                </button>
                <button class="open-folder-btn" type="button" @click.stop="$emit('open-folder')">
                  <svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" class="btn-icon-tiny">
                    <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                  </svg>
                  打开文件夹
                </button>
              </template>
            </div>
          </div>

          <!-- Circular check icon in top right of dropzone -->
          <div class="checkmark-circle">
            <svg viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
          </div>
        </div>
      </template>
      <template v-else>
        <div class="empty-drop-content">
          <!-- Elegant upload document icon -->
          <svg viewBox="0 0 24 24" width="40" height="40" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round" class="upload-icon">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
            <line x1="12" y1="18" x2="12" y2="12"/>
            <polyline points="9 15 12 12 15 15"/>
          </svg>
          <span class="drop-title">拖入 Excel 或点击选择</span>
          <span class="drop-subtitle">支持 .xlsx / .xls，一次整理为标准长表</span>
        </div>
      </template>
    </div>

    <!-- Configuration fields & Organize action aligned horizontally -->
    <div class="settings-row">
      <div class="horizontal-controls">
        <label class="field-item">
          <span class="label-text">总价区间</span>
          <div class="input-spinner-wrapper">
            <input
              type="number"
              :value="interval"
              :disabled="disabled"
              min="1"
              @input="$emit('update:interval', $event.target.value)"
            />
            <span class="unit-text">万元</span>
          </div>
          <span class="help-trigger" title="划分房价区间的间距，如每 50 万元为一个区间">?</span>
        </label>

        <label class="toggle-switch-wrapper">
          <span class="label-text">扫描全部工作表</span>
          <div class="switch-control">
            <input
              type="checkbox"
              :checked="allSheets"
              :disabled="disabled"
              @change="$emit('update:allSheets', $event.target.checked)"
            />
            <span class="switch-slider"></span>
          </div>
          <span class="help-trigger" title="开启后会扫描 Excel 中所有的 Sheet，关闭则只整理第一个可用 Sheet">?</span>
        </label>
      </div>

      <button
        class="primary-button organize-btn"
        type="button"
        :disabled="disabled || !filePath"
        @click="$emit('normalize')"
      >
        <template v-if="processing">
          <!-- Spinner icon -->
          <svg class="spinner-icon" viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="3" fill="none">
            <circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="10"/>
          </svg>
          {{ step === 'analyze' ? '正在分析...' : '正在整理...' }}
        </template>
        <template v-else>
          {{ normalizedPath ? '重新整理' : '整理标准表' }} <span class="arrow">&gt;</span>
        </template>
      </button>
    </div>
  </section>
</template>
