<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useVideoStore } from '../stores/video'

const store = useVideoStore()

// Keyboard shortcuts
function handleKeydown(e: KeyboardEvent) {
  if ((e.target as HTMLElement).tagName === 'INPUT' || 
      (e.target as HTMLElement).tagName === 'SELECT') {
    return
  }
  
  switch (e.key) {
    case ' ':
      e.preventDefault()
      store.togglePlayback()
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
  store.stopPlayback()
})

function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}
</script>

<template>
  <div class="flex flex-col h-full">
    <!-- Video Area -->
    <div class="flex-1 flex items-center justify-center bg-black relative overflow-hidden">
      <img
        v-if="store.currentFrameImage"
        :src="store.currentFrameImage"
        :alt="`Frame ${store.currentFrame}`"
        class="max-w-full max-h-full object-contain select-none"
        draggable="false"
      />
      <div v-else class="text-gray-500 flex flex-col items-center gap-2">
        <div class="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
        <span>Upload a video to start</span>
      </div>
    </div>
    
    <!-- Controls Bar - Separate from video -->
    <div class="h-14 bg-gray-900 border-t border-gray-700 flex items-center px-4 gap-3 flex-shrink-0">
      <!-- Play/Pause -->
      <button
        class="w-9 h-9 flex items-center justify-center bg-gray-700 hover:bg-gray-600 rounded text-white"
        @click="store.togglePlayback()"
      >
        <span v-if="store.isPlaying">⏸</span>
        <span v-else>▶</span>
      </button>
      
      <!-- Prev Frame -->
      <button
        class="w-9 h-9 flex items-center justify-center bg-gray-700 hover:bg-gray-600 rounded text-white text-xs"
        @click="store.prevFrame()"
        :disabled="store.currentFrame === 0"
      >
        ◀
      </button>
      
      <!-- Next Frame -->
      <button
        class="w-9 h-9 flex items-center justify-center bg-gray-700 hover:bg-gray-600 rounded text-white text-xs"
        @click="store.nextFrame()"
        :disabled="store.currentFrame >= store.totalFrames - 1"
      >
        ▶
      </button>
      
      <!-- Separator -->
      <div class="w-px h-6 bg-gray-600" />
      
      <!-- Time -->
      <span class="text-white text-sm font-mono">
        {{ formatTime(store.currentTime) }} / {{ formatTime(store.duration) }}
      </span>
      
      <!-- Frame -->
      <span class="text-gray-400 text-sm">
        F: {{ store.currentFrame }}/{{ store.totalFrames }}
      </span>
      
      <!-- Spacer -->
      <div class="flex-1" />
      
      <!-- Speed -->
      <select
        v-model="store.playbackSpeed"
        class="bg-gray-700 text-white text-sm px-2 py-1 rounded border border-gray-600"
      >
        <option :value="0.25">0.25x</option>
        <option :value="0.5">0.5x</option>
        <option :value="1">1x</option>
        <option :value="2">2x</option>
        <option :value="4">4x</option>
      </select>
    </div>
  </div>
</template>
