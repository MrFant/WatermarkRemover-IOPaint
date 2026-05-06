<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useVideoStore } from '../stores/video'

const store = useVideoStore()
const containerRef = ref<HTMLDivElement | null>(null)
const imgRef = ref<HTMLImageElement | null>(null)

// Playback control
let playbackTimer: number | null = null

function startPlayback() {
  if (playbackTimer) return
  
  store.isPlaying = true
  const interval = 1000 / (store.fps * store.playbackSpeed)
  
  playbackTimer = window.setInterval(async () => {
    if (store.currentFrame >= store.totalFrames - 1) {
      stopPlayback()
      return
    }
    await store.nextFrame()
  }, interval)
}

function stopPlayback() {
  if (playbackTimer) {
    clearInterval(playbackTimer)
    playbackTimer = null
  }
  store.isPlaying = false
}

function togglePlayback() {
  if (store.isPlaying) {
    stopPlayback()
  } else {
    startPlayback()
  }
}

// Keyboard shortcuts
function handleKeydown(e: KeyboardEvent) {
  switch (e.key) {
    case ' ':
      e.preventDefault()
      togglePlayback()
      break
    case 'ArrowRight':
      e.preventDefault()
      store.nextFrame()
      break
    case 'ArrowLeft':
      e.preventDefault()
      store.prevFrame()
      break
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
  stopPlayback()
})

// Format time
function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  const ms = Math.floor((seconds % 1) * 100)
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`
}
</script>

<template>
  <div ref="containerRef" class="w-full h-full flex items-center justify-center relative">
    <!-- Frame Image -->
    <img
      v-if="store.currentFrameImage"
      ref="imgRef"
      :src="store.currentFrameImage"
      :alt="`Frame ${store.currentFrame}`"
      class="max-w-full max-h-full object-contain"
    />
    
    <!-- Loading State -->
    <div v-else class="text-gray-500">
      Loading frame...
    </div>
    
    <!-- Overlay Controls -->
    <div class="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-4">
      <div class="flex items-center gap-4">
        <!-- Play/Pause -->
        <button
          class="text-white hover:text-blue-400 transition-colors"
          @click="togglePlayback"
        >
          <span v-if="store.isPlaying">⏸</span>
          <span v-else>▶</span>
        </button>
        
        <!-- Frame Navigation -->
        <button
          class="text-white hover:text-blue-400 transition-colors text-sm"
          @click="store.prevFrame()"
          :disabled="store.currentFrame === 0"
        >
          ◀◀
        </button>
        
        <button
          class="text-white hover:text-blue-400 transition-colors text-sm"
          @click="store.nextFrame()"
          :disabled="store.currentFrame >= store.totalFrames - 1"
        >
          ▶▶
        </button>
        
        <!-- Time Display -->
        <span class="text-white text-sm font-mono">
          {{ formatTime(store.currentTime) }} / {{ formatTime(store.duration) }}
        </span>
        
        <!-- Frame Display -->
        <span class="text-gray-400 text-sm">
          Frame: {{ store.currentFrame }} / {{ store.totalFrames }}
        </span>
        
        <!-- Spacer -->
        <div class="flex-1" />
        
        <!-- Speed Control -->
        <select
          v-model="store.playbackSpeed"
          class="bg-gray-800 text-white text-sm px-2 py-1 rounded border border-gray-600"
        >
          <option :value="0.25">0.25x</option>
          <option :value="0.5">0.5x</option>
          <option :value="1">1x</option>
          <option :value="2">2x</option>
          <option :value="4">4x</option>
        </select>
      </div>
    </div>
  </div>
</template>
