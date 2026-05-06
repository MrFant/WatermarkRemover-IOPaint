<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useVideoStore } from '../stores/video'

const store = useVideoStore()
const timelineRef = ref<HTMLDivElement | null>(null)
const isDragging = ref(false)

// Selection for manual annotation
const selectionStart = ref<number | null>(null)
const selectionEnd = ref<number | null>(null)
const isSelecting = ref(false)

const frameWidth = computed(() => {
  if (!store.totalFrames) return 0
  return Math.max(2, 800 / store.totalFrames)
})

const currentProgress = computed(() => {
  if (!store.totalFrames) return 0
  return (store.currentFrame / store.totalFrames) * 100
})

// Format time
function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

// Handle timeline click
function handleTimelineClick(e: MouseEvent) {
  if (!timelineRef.value || !store.totalFrames) return
  
  const rect = timelineRef.value.getBoundingClientRect()
  const x = e.clientX - rect.left
  const progress = x / rect.width
  const frameIndex = Math.floor(progress * store.totalFrames)
  
  store.loadFrame(Math.max(0, Math.min(frameIndex, store.totalFrames - 1)))
}

// Handle selection
function handleMouseDown(e: MouseEvent) {
  if (!timelineRef.value || !store.totalFrames) return
  
  const rect = timelineRef.value.getBoundingClientRect()
  const x = e.clientX - rect.left
  const progress = x / rect.width
  const frameIndex = Math.floor(progress * store.totalFrames)
  
  selectionStart.value = frameIndex
  selectionEnd.value = frameIndex
  isSelecting.value = true
}

function handleMouseMove(e: MouseEvent) {
  if (!isSelecting.value || !timelineRef.value || !store.totalFrames) return
  
  const rect = timelineRef.value.getBoundingClientRect()
  const x = e.clientX - rect.left
  const progress = x / rect.width
  const frameIndex = Math.floor(progress * store.totalFrames)
  
  selectionEnd.value = Math.max(0, Math.min(frameIndex, store.totalFrames - 1))
}

function handleMouseUp() {
  isSelecting.value = false
}

// Selection style
const selectionStyle = computed(() => {
  if (selectionStart.value === null || selectionEnd.value === null || !store.totalFrames) {
    return { display: 'none' }
  }
  
  const start = Math.min(selectionStart.value, selectionEnd.value)
  const end = Math.max(selectionStart.value, selectionEnd.value)
  
  const left = (start / store.totalFrames) * 100
  const width = ((end - start) / store.totalFrames) * 100
  
  return {
    left: `${left}%`,
    width: `${width}%`,
  }
})

// Clear selection
function clearSelection() {
  selectionStart.value = null
  selectionEnd.value = null
}

// Expose selection for parent
defineExpose({
  selectionStart,
  selectionEnd,
  clearSelection,
})
</script>

<template>
  <div class="h-full flex flex-col p-4">
    <!-- Time markers -->
    <div class="flex justify-between text-xs text-gray-500 mb-1">
      <span>0:00</span>
      <span>{{ formatTime(store.duration * 0.25) }}</span>
      <span>{{ formatTime(store.duration * 0.5) }}</span>
      <span>{{ formatTime(store.duration * 0.75) }}</span>
      <span>{{ formatTime(store.duration) }}</span>
    </div>
    
    <!-- Timeline -->
    <div
      ref="timelineRef"
      class="flex-1 relative bg-gray-800 rounded-lg cursor-pointer overflow-hidden"
      @click="handleTimelineClick"
      @mousedown="handleMouseDown"
      @mousemove="handleMouseMove"
      @mouseup="handleMouseUp"
      @mouseleave="handleMouseUp"
    >
      <!-- Mask regions -->
      <div
        v-for="mask in store.masks"
        :key="mask.region_id"
        class="absolute top-0 bottom-0 opacity-50"
        :class="mask.source === 'auto' ? 'bg-blue-500' : 'bg-green-500'"
        :style="{
          left: `${(mask.start_frame / store.totalFrames) * 100}%`,
          width: `${((mask.end_frame - mask.start_frame) / store.totalFrames) * 100}%`,
        }"
      />
      
      <!-- Selection -->
      <div
        v-if="selectionStart !== null && selectionEnd !== null"
        class="absolute top-0 bottom-0 bg-yellow-500/30 border-y-2 border-yellow-500"
        :style="selectionStyle"
      />
      
      <!-- Playhead -->
      <div
        class="absolute top-0 bottom-0 w-0.5 bg-red-500 z-10"
        :style="{ left: `${currentProgress}%` }"
      >
        <div class="absolute -top-1 left-1/2 -translate-x-1/2 w-3 h-3 bg-red-500 rounded-full" />
      </div>
    </div>
    
    <!-- Selection info -->
    <div v-if="selectionStart !== null && selectionEnd !== null" class="mt-2 flex items-center gap-4 text-sm">
      <span class="text-gray-400">
        Selection: 
        <span class="text-white">
          {{ formatTime(Math.min(selectionStart, selectionEnd) / store.fps) }}
          -
          {{ formatTime(Math.max(selectionStart, selectionEnd) / store.fps) }}
        </span>
        ({{ Math.abs(selectionEnd - selectionStart) }} frames)
      </span>
      <button
        class="text-xs text-blue-400 hover:text-blue-300"
        @click="clearSelection"
      >
        Clear
      </button>
    </div>
    
    <!-- Legend -->
    <div class="mt-2 flex items-center gap-4 text-xs text-gray-500">
      <div class="flex items-center gap-1">
        <div class="w-3 h-3 bg-blue-500/50 rounded" />
        <span>Auto detection</span>
      </div>
      <div class="flex items-center gap-1">
        <div class="w-3 h-3 bg-green-500/50 rounded" />
        <span>Manual annotation</span>
      </div>
      <div class="flex items-center gap-1">
        <div class="w-3 h-3 bg-yellow-500/50 rounded" />
        <span>Selection</span>
      </div>
    </div>
  </div>
</template>
