<script setup>
defineProps({
  converted: Array,
  hasOutput: Boolean,
  skipped: Array,
  sheets: Array,
  selectedSheet: String,
  disabled: Boolean,
})

defineEmits(['update:selectedSheet', 'refresh-sheets', 'open-result', 'open-folder'])
</script>

<template>
  <section class="panel result-panel">
    <div class="panel-heading">
      <div>
        <h2>整理结果</h2>
        <p>{{ converted.length ? `${converted.length} 个表已整理` : '整理完成后显示转换结果' }}</p>
      </div>
      <div class="button-row">
        <button class="secondary-button" type="button" :disabled="disabled || !hasOutput" @click="$emit('open-result')">
          打开整理表
        </button>
        <button class="secondary-button" type="button" :disabled="disabled || !hasOutput" @click="$emit('open-folder')">
          打开文件夹
        </button>
      </div>
    </div>

    <div class="table-wrap compact">
      <table>
        <thead>
          <tr>
            <th>来源</th>
            <th>输出表</th>
            <th>行数</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in converted" :key="`${item.source_sheet}-${item.output_sheet}`">
            <td>{{ item.source_sheet }}</td>
            <td>{{ item.output_sheet }}</td>
            <td>{{ item.rows }}</td>
            <td><span class="badge success">已整理</span></td>
          </tr>
          <tr v-for="item in skipped" :key="`skip-${item.source_sheet}`">
            <td>{{ item.source_sheet }}</td>
            <td colspan="2">{{ item.reason }}</td>
            <td><span class="badge muted">已跳过</span></td>
          </tr>
          <tr v-if="!converted.length && !skipped.length">
            <td colspan="4" class="empty-cell">暂无整理结果</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="sheet-picker">
      <label>
        <span>分析来源</span>
        <select
          :value="selectedSheet"
          :disabled="disabled || !sheets.length"
          @change="$emit('update:selectedSheet', $event.target.value)"
        >
          <option value="">请选择标准表</option>
          <option v-for="sheet in sheets" :key="sheet" :value="sheet">{{ sheet }}</option>
        </select>
      </label>
      <button class="secondary-button" type="button" :disabled="disabled" @click="$emit('refresh-sheets')">
        刷新
      </button>
    </div>
  </section>
</template>
