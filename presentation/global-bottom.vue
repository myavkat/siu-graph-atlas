<script setup lang="ts">
import { useNav } from '@slidev/client'
import { computed } from 'vue'

const { currentPage, total } = useNav()
const showFootline = computed(() => currentPage.value > 1 && currentPage.value < total.value)
</script>

<template>
  <footer
    v-if="showFootline"
    class="fixed left-9 right-9 bottom-2.5 flex items-center justify-between text-[11px] text-[#6B7280] border-t border-[#E5DFD5] pt-1 pointer-events-none select-none z-30"
  >
    <span>SIU 2020-2026 Paper Networks</span>
    <span class="tabular-nums">{{ currentPage }} / {{ total }}</span>
  </footer>
</template>
