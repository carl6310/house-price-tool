<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  preview: {
    type: Object,
    default: () => ({ columns: [], rows: [] })
  },
  sheets: {
    type: Array,
    default: () => []
  },
  selectedSheet: {
    type: String,
    default: ''
  },
  disabled: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:selectedSheet', 'refresh-sheets'])

const onlyShowMissing = defineModel('onlyShowMissing', { type: Boolean, default: false })
const isCollapsed = ref(false)
const flashActive = ref(false)

const emptyUnitTypeValues = new Set(['', '-', '—', 'nan', 'None'])
const numericCols = ['面积', '单价', '总价']

const typeColIndex = computed(() => {
  if (!props.preview?.columns) return -1
  return props.preview.columns.indexOf('户型')
})

function isMissingValue(val) {
  if (val === null || val === undefined) return true
  const s = String(val).trim()
  return emptyUnitTypeValues.has(s)
}

function isNumericColumn(cellIndex) {
  if (!props.preview?.columns) return false
  const colName = props.preview.columns[cellIndex]
  return numericCols.includes(colName)
}

function formatCellValue(cell, cellIndex) {
  if (cell === null || cell === undefined || cell === '') return ''
  if (!props.preview?.columns) return cell
  const colName = props.preview.columns[cellIndex]
  if (numericCols.includes(colName)) {
    const num = Number(cell)
    if (!isNaN(num)) {
      if (colName === '面积') {
        return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
      }
      return num.toLocaleString('zh-CN')
    }
  }
  return cell
}

const filteredRows = computed(() => {
  if (!props.preview?.rows) return []
  const idx = typeColIndex.value
  if (idx === -1 || !onlyShowMissing.value) return props.preview.rows
  return props.preview.rows.filter(row => isMissingValue(row[idx]))
})

const previewLabel = computed(() => {
  if (!props.preview?.rows?.length) return '选择标准表后显示预览'
  const total = props.preview.rows.length
  const missingCount = props.preview.rows.filter(row => isMissingValue(row[typeColIndex.value])).length
  if (onlyShowMissing.value) {
    return `显示缺失户型 ${filteredRows.value.length} 行 / 共 ${total} 行`
  }
  return `显示前 ${total} 行，缺失户型 ${missingCount} 行`
})

function handleSheetChange(event) {
  emit('update:selectedSheet', event.target.value)
}

watch(onlyShowMissing, (newVal) => {
  if (newVal) {
    flashActive.value = true
    setTimeout(() => {
      flashActive.value = false
    }, 1800)
  }
})
</script>

<template>
  <section class="panel preview-panel">
    <div class="panel-heading">
      <div>
        <h2>标准表预览</h2>
        <p>{{ previewLabel }}</p>
      </div>
      <div class="preview-actions">
        <!-- Sheet Selector inside preview card -->
        <div class="sheet-select-wrapper" v-if="sheets && sheets.length">
          <select
            class="sheet-select"
            :value="selectedSheet"
            :disabled="disabled"
            @change="handleSheetChange"
          >
            <option value="">选择工作表</option>
            <option v-for="sheet in sheets" :key="sheet" :value="sheet">{{ sheet }}</option>
          </select>
          <button class="icon-button refresh-btn" type="button" :disabled="disabled" @click="$emit('refresh-sheets')" title="刷新工作表">
            <svg viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l.73-.73"/>
            </svg>
          </button>
        </div>

        <label class="checkbox-label" v-if="preview.rows?.length && typeColIndex !== -1">
          <input type="checkbox" v-model="onlyShowMissing" />
          <span>仅显示缺失户型行</span>
        </label>

        <button class="collapse-btn" type="button" @click="isCollapsed = !isCollapsed">
          {{ isCollapsed ? '展开 ∨' : '收起 ∧' }}
        </button>
      </div>
    </div>

    <div class="table-wrap preview" v-show="!isCollapsed">
      <table>
        <thead>
          <tr>
            <th
              v-for="column in preview.columns"
              :key="column"
              :class="{ 'numeric-col': numericCols.includes(column) }"
            >
              {{ column }}
            </th>
          </tr>
        </thead>
        <tbody>
          <!-- Skeleton loader rows displayed while importing/normalizing -->
          <template v-if="disabled && !preview.rows?.length">
            <tr v-for="i in 5" :key="'skeleton-' + i" class="skeleton-row">
              <td v-for="colIndex in (preview.columns?.length || 8)" :key="colIndex">
                <div class="skeleton-line" :style="{ width: colIndex === 1 ? '40%' : '85%' }"></div>
              </td>
            </tr>
          </template>

          <template v-else>
            <tr v-for="(row, rowIndex) in filteredRows" :key="rowIndex">
              <td v-for="(cell, cellIndex) in row" :key="cellIndex"
                  :class="{
                    'missing-cell': cellIndex === typeColIndex && isMissingValue(cell),
                    'type-column': cellIndex === typeColIndex,
                    'numeric-col': isNumericColumn(cellIndex)
                  }">
                <template v-if="cellIndex === typeColIndex && isMissingValue(cell)">
                  <span class="cell-text">{{ cell }}</span>
                  <span :class="['warning-badge', { 'flash-focus': flashActive }]" title="户型缺失">!</span>
                </template>
                <template v-else>
                  {{ formatCellValue(cell, cellIndex) }}
                </template>
              </td>
            </tr>
            <!-- Success state when filtering and all complete -->
            <tr v-if="onlyShowMissing && !filteredRows.length && preview.rows?.length">
              <td :colspan="preview.columns?.length || 1" class="all-complete-cell">
                <div class="success-alert">
                  <span class="success-icon">🎉</span>
                  <span class="success-text">所有户型均已补全！可以开始生成分析表。</span>
                </div>
              </td>
            </tr>
            <!-- Empty state when no data -->
            <tr v-if="!preview.rows?.length">
              <td class="empty-cell" :colspan="Math.max(preview.columns?.length || 1, 1)">暂无预览数据</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>
