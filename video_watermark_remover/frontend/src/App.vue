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
  <div class="min-h-screen flex flex-col">
    <!-- Header -->
    <header class="bg-gray-900 border-b border-gray-700 px-6 py-3">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-3">
          <div class="text-2xl">🎬</div>
          <h1 class="text-xl font-bold">Video Watermark Remover</h1>
        </div>
        <div v-if="store.session" class="flex items-center gap-4 text-sm text-gray-400">
          <span>{{ store.session.filename }}</span>
          <span>{{ store.session.width }}x{{ store.session.height }}</span>
          <span>{{ store.fps.toFixed(1) }} fps</span>
          <span>{{ store.duration.toFixed(1) }}s</span>
        </div>
      </div>
    </header>

    <!-- Main Content -->
    <main class="flex-1 flex">
      <!-- Upload Screen -->
      <div v-if="!store.session" class="flex-1 flex items-center justify-center">
        <UploadPanel />
      </div>

      <!-- Editor Screen -->
      <template v-else>
        <!-- Left Panel - Tools -->
        <aside class="w-64 bg-gray-900 border-r border-gray-700 p-4 flex flex-col gap-4">
          <ControlPanel v-model:tool="activeTool" />
        </aside>

        <!-- Center - Video & Canvas -->
        <div class="flex-1 flex flex-col">
          <!-- Video Player -->
          <div class="flex-1 relative bg-black">
            <VideoPlayer />
            <AnnotationCanvas :tool="activeTool" />
          </div>

          <!-- Timeline -->
          <div class="h-32 bg-gray-900 border-t border-gray-700">
            <Timeline />
          </div>
        </div>
      </template>
    </main>

    <!-- Error Toast -->
    <div
      v-if="store.error"
      class="fixed bottom-4 right-4 bg-red-600 text-white px-4 py-3 rounded-lg shadow-lg flex items-center gap-2"
    >
      <span>{{ store.error }}</span>
      <button @click="store.error = ''" class="hover:text-gray-200">✕</button>
    </div>
  </div>
</template>
