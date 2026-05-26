<script setup>
defineProps({
  toast: Object,
})
</script>

<template>
  <Transition name="toast">
    <div v-if="toast" :key="toast.id" :class="['toast', toast.type]">
      {{ toast.message }}
    </div>
  </Transition>
</template>
