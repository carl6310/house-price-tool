<script setup>
import { computed } from 'vue'

const props = defineProps({
  quality: {
    type: Object,
    default: () => ({ total: 0, complete: 0, missing: 0, required: [], advice: '选择文件后点击整理标准表。' })
  },
  rate: {
    type: Number,
    default: 0
  },
  disabled: {
    type: Boolean,
    default: false
  },
  canAnalyze: {
    type: Boolean,
    default: false
  },
  processing: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['refresh-quality', 'analyze', 'locate-missing'])

// Circumference of r=40 is 2 * pi * 40 = 251.2
const strokeDashoffset = computed(() => {
  const clampedRate = Math.max(0, Math.min(100, props.rate || 0))
  return 251.2 - (251.2 * clampedRate) / 100
})

const hasUnitTypeIssue = computed(() => {
  return (props.quality?.missing || 0) > 0 || Boolean(props.quality?.required?.length)
})
</script>

<template>
  <section class="panel validation-panel">
    <div class="panel-heading">
      <div>
        <h2>户型校验 <span class="help-trigger" title="检查 Excel 标准表中每套房源是否都填写了户型字段">?</span></h2>
      </div>
    </div>

    <!-- 2-column layout for ring progress and list of stats -->
    <div class="metric-layout-row">
      <!-- Left: SVG Circle Progress Ring -->
      <div class="progress-ring-wrapper">
        <svg class="progress-ring" width="96" height="96">
          <circle
            class="progress-ring-track"
            stroke="#f1f5f9"
            stroke-width="7"
            fill="transparent"
            r="40"
            cx="48"
            cy="48"
          />
          <circle
            class="progress-ring-bar"
            stroke="var(--accent-primary)"
            stroke-width="7"
            fill="transparent"
            r="40"
            cx="48"
            cy="48"
            stroke-linecap="round"
            stroke-dasharray="251.2"
            :stroke-dashoffset="strokeDashoffset"
          />
        </svg>
        <div class="progress-ring-label">
          <span class="percentage">{{ rate }}%</span>
          <span class="label">完整率</span>
        </div>
      </div>

      <!-- Right: List of statistics aligned vertically -->
      <div class="metrics-bullets">
        <div class="bullet-item">
          <span class="bullet-dot bg-grey"></span>
          <span class="bullet-label">总套数</span>
          <strong class="bullet-value">{{ quality.total || 0 }}</strong>
        </div>
        <div class="bullet-item">
          <span class="bullet-dot bg-teal"></span>
          <span class="bullet-label">已补户型</span>
          <strong class="bullet-value text-teal">{{ quality.complete || 0 }}</strong>
        </div>
        <div class="bullet-item">
          <span class="bullet-dot bg-orange"></span>
          <span class="bullet-label">缺失户型</span>
          <strong class="bullet-value text-orange">{{ quality.missing || 0 }}</strong>
        </div>
      </div>
    </div>

    <!-- Advice text & Scroll link -->
    <div class="validation-advice-box">
      <div class="advice-content">
        <span class="info-icon">ⓘ</span>
        <p class="advice-text">{{ quality.advice }}</p>
      </div>
      <button
        v-if="quality.missing > 0"
        class="locate-link-btn"
        type="button"
        @click="$emit('locate-missing')"
      >
        在预览中定位缺失行 &gt;
      </button>

      <!-- Explicitly list issues if any -->
      <ul class="issue-bullets" v-if="quality.required?.length">
        <li v-for="issue in quality.required" :key="issue">{{ issue }}</li>
      </ul>
      <span v-if="hasUnitTypeIssue" class="hint-small">这些值会按未填写处理：空白、-、—、nan、None</span>
    </div>

    <!-- Action buttons side-by-side at the bottom -->
    <div class="buttons-grid">
      <button
        class="secondary-button refresh-validation-btn"
        type="button"
        :disabled="disabled || processing"
        @click="$emit('refresh-quality')"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" class="btn-icon">
          <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l.73-.73"/>
        </svg>
        刷新校验
      </button>

      <button
        class="primary-button analyze-action-btn"
        type="button"
        :disabled="!canAnalyze || processing"
        @click="$emit('analyze')"
      >
        <template v-if="processing">
          <svg class="spinner-icon" viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="3" fill="none">
            <circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="10"/>
          </svg>
          正在分析...
        </template>
        <template v-else>
          <!-- Modern stroke bar chart icon -->
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="btn-icon">
            <line x1="18" y1="20" x2="18" y2="10" />
            <line x1="12" y1="20" x2="12" y2="4" />
            <line x1="6" y1="20" x2="6" y2="14" />
          </svg>
          生成分析表
        </template>
      </button>
    </div>
  </section>
</template>
