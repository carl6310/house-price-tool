<script setup>
defineProps({
  logs: {
    type: Array,
    default: () => []
  }
})

defineEmits(['clear-logs'])

function parseLog(line) {
  const match = line.match(/^\[(\d{2}:\d{2}:\d{2})\]\s*(.*)/)
  if (match) {
    return { time: match[1], text: match[2] }
  }
  return { time: '', text: line }
}

function isError(text) {
  if (!text) return false
  return text.includes('Error') || text.includes('失败') || text.includes('错误') || text.includes('failed')
}

function isWarning(text) {
  if (!text) return false
  return text.includes('Warning') || text.includes('警告') || text.includes('跳过') || text.includes('skip')
}
</script>

<template>
  <section class="panel log-panel">
    <div class="panel-heading">
      <div>
        <h2>操作日志</h2>
      </div>
      <button
        class="clear-log-btn text-link-btn"
        type="button"
        :disabled="!logs.length"
        @click="$emit('clear-logs')"
      >
        <!-- Trash icon -->
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" class="btn-icon">
          <polyline points="3 6 5 6 21 6"/>
          <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
          <line x1="10" y1="11" x2="10" y2="17"/>
          <line x1="14" y1="11" x2="14" y2="17"/>
        </svg>
        清空日志
      </button>
    </div>
    <div class="log-list-wrapper">
      <div v-for="(line, index) in logs" :key="index" :class="['log-item', { 'is-error': isError(parseLog(line).text), 'is-warning': isWarning(parseLog(line).text) }]">
        <span class="log-dot"></span>
        <span class="log-time" v-if="parseLog(line).time">{{ parseLog(line).time }}</span>
        <span class="log-text">{{ parseLog(line).text }}</span>
      </div>
      <div v-if="!logs.length" class="empty-logs">暂无操作日志</div>
    </div>
  </section>
</template>
