<script setup lang="ts">
import { ref } from 'vue'
import { useVideoStore } from './stores/video'
import UploadPanel from './components/UploadPanel.vue'
import VideoPlayer from './components/VideoPlayer.vue'
import Timeline from './components/Timeline.vue'
import AnnotationCanvas from './components/AnnotationCanvas.vue'
import ControlPanel from './components/ControlPanel.vue'

const store = useVideoStore()
const activeTool = ref<'select' | 'rect' | 'brush' | 'eraser'>('select')
</script>

<template>
  <div class="h-screen flex flex-col bg-gray-800 text-white overflow-hidden">
    <!-- Header -->
    <header class="bg-gray-900 border-b border-gray-700 px-4 py-2 flex-shrink-0">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="text-lg">🎬</span>
          <h1 class="text-base font-semibold">Video Watermark Remover</h1>
        </div>
        <div v-if="store.session" class="flex items-center gap-3 text-xs text-gray-400">
          <span>{{ store.session.filename }}</span>
          <span>{{ store.session.width }}x{{ store.session.height }}</span>
          <span>{{ store.fps.toFixed(1) }}fps</span>
          <span>{{ store.duration.toFixed(1) }}s</span>
        </div>
      </div>
    </header>

    <!-- Main -->
    <div class="flex-1 flex overflow-hidden">
      <!-- Upload Screen -->
      <div v-if="!store.session" class="flex-1 flex items-center justify-center">
        <UploadPanel />
      </div>

      <!-- Editor -->
      <template v-else>
        <!-- Left Panel -->
        <aside class="w-56 bg-gray-900 border-r border-gray-700 overflow-y-auto flex-shrink-0">
          <ControlPanel v-model:tool="activeTool" />
        </aside>

        <!-- Center -->
        <div class="flex-1 flex flex-col overflow-hidden">
          <!-- Video -->
          <div class="flex-1 relative overflow-hidden bg-black">
            <VideoPlayer />
            <AnnotationCanvas :tool="activeTool" />
          </div>
          
          <!-- Timeline -->
          <div class="h-24 bg-gray-900 border-t border-gray-700 flex-shrink-0">
            <Timeline />
          </div>
        </div>
      </template>
    </div>

    <!-- Toasts -->
    <div class="fixed bottom-28 right-4 flex flex-col gap-2 z-50">
      <div
        v-if="store.error"
        class="bg-red-600 text-white px-3 py-2 rounded shadow-lg text-xs max-w-xs"
      >
        <div class="flex items-start gap-2">
          <span class="flex-1">{{ store.error }}</span>
          <button @click="store.error = ''" class="font-bold">✕</button>
        </div>
      </div>
      <div
        v-if="store.successMessage"
        class="bg-green-600 text-white px-3 py-2 rounded shadow-lg text-xs max-w-xs"
      >
        <div class="flex items-start gap-2">
          <span class="flex-1">{{ store.successMessage }}</span>
          <button @click="store.successMessage = ''" class="font-bold">✕</button>
        </div>
      </div>
    </div>
  </div>
</template>
