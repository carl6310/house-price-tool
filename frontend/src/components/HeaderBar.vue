<script setup>
const props = defineProps({
  step: {
    type: String,
    required: true,
  },
})

const steps = [
  { key: 'select', label: '导入文件' },
  { key: 'normalize', label: '整理标准表' },
  { key: 'review', label: '补户型' },
  { key: 'done', label: '生成分析表' },
]

const order = steps.map((item) => item.key)

function stateFor(key) {
  const activeStep = props.step === 'analyze' ? 'done' : props.step
  const current = order.indexOf(activeStep)
  const index = order.indexOf(key)
  if (index < current) return 'done'
  if (index === current) return 'active'
  return 'idle'
}
</script>

<template>
  <header class="header-bar-container">
    <h1 class="app-title">房价整理工作台</h1>
    <ol class="steps-timeline" aria-label="处理步骤">
      <li v-for="(item, index) in steps" :key="item.key" :class="['step-item', stateFor(item.key)]">
        <span class="step-connector" v-if="index > 0"></span>
        <span class="step-badge">
          <template v-if="stateFor(item.key) === 'done'">✓</template>
          <template v-else>{{ index + 1 }}</template>
        </span>
        <span class="step-name">{{ item.label }}</span>
      </li>
    </ol>
  </header>
</template>
