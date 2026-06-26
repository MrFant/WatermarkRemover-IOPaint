<script setup lang="ts">
import { ref, computed } from 'vue'
import { useVideoStore } from '../stores/video'

const props = defineProps<{
  tool: 'select' | 'rect' | 'brush' | 'eraser'
}>()

const emit = defineEmits<{
  (e: 'update:tool', value: 'select' | 'rect' | 'brush' | 'eraser'): void
}>()

const store = useVideoStore()

// Detection settings
const detectionStrategy = ref('periodic')
const detectionInterval = ref(30)

// Processing settings
const inpaintModel = ref('lama')
const useFp16 = ref(false)
const resizeRatio = ref(1.0)
const keepAudio = ref(true)

// Computed
const hasMasks = computed(() => store.masks.length > 0)
const canProcess = computed(() => store.sessionId && hasMasks.value && !store.isProcessing)

// Tools
const tools = [
  { id: 'select', icon: '👆', label: 'Select' },
  { id: 'rect', icon: '⬜', label: 'Rectangle' },
  { id: 'brush', icon: '🖌️', label: 'Brush' },
  { id: 'eraser', icon: '🧹', label: 'Eraser' },
] as const

// Actions
async function runDetection() {
  if (!store.sessionId) {
    store.error = 'Please upload a video first'
    return
  }
  await store.detectWatermarks(detectionStrategy.value, detectionInterval.value)
}

async function runProcessing() {
  if (!store.sessionId) {
    store.error = 'Please upload a video first'
    return
  }
  if (store.masks.length === 0) {
    store.error = 'No masks. Please detect watermarks or add manual masks first.'
    return
  }
  await store.processVideo(
    inpaintModel.value,
    useFp16.value,
    resizeRatio.value,
    keepAudio.value
  )
}

async function downloadResult() {
  await store.downloadResult()
}

function resetAll() {
  store.reset()
}
</script>

<template>
  <div class="p-3 space-y-4">
    <!-- Tools Section -->
    <div>
      <h3 class="text-xs font-medium text-gray-400 uppercase mb-2">Tools</h3>
      <div class="grid grid-cols-2 gap-1.5">
        <button
          v-for="t in tools"
          :key="t.id"
          class="px-2 py-1.5 text-xs rounded transition-colors"
          :class="tool === t.id ? 'bg-blue-600 text-white' : 'bg-gray-700 text-gray-300 hover:bg-gray-600'"
          @click="emit('update:tool', t.id)"
        >
          {{ t.icon }} {{ t.label }}
        </button>
      </div>
    </div>
    
    <!-- Detection Section -->
    <div class="border-t border-gray-700 pt-3">
      <h3 class="text-xs font-medium text-gray-400 uppercase mb-2">Auto Detection</h3>
      
      <div class="space-y-2">
        <select v-model="detectionStrategy" class="w-full bg-gray-800 text-white text-xs px-2 py-1.5 rounded border border-gray-600">
          <option value="first_frame">First Frame</option>
          <option value="periodic">Periodic</option>
          <option value="scene_change">Scene Change</option>
          <option value="difference">Difference</option>
        </select>
        
        <div v-if="detectionStrategy === 'periodic'" class="flex items-center gap-2">
          <label class="text-xs text-gray-500">Interval:</label>
          <input
            v-model.number="detectionInterval"
            type="number"
            min="1"
            max="300"
            class="flex-1 bg-gray-800 text-white text-xs px-2 py-1 rounded border border-gray-600"
          />
        </div>
        
        <button
          class="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white text-xs py-2 rounded"
          :disabled="store.isDetecting || !store.sessionId"
          @click="runDetection"
        >
          {{ store.isDetecting ? 'Detecting...' : '🔍 Detect Watermarks' }}
        </button>
      </div>
    </div>
    
    <!-- Masks Section -->
    <div class="border-t border-gray-700 pt-3">
      <h3 class="text-xs font-medium text-gray-400 uppercase mb-2">
        Masks ({{ store.masks.length }})
      </h3>
      
      <div v-if="store.masks.length === 0" class="text-xs text-gray-500 bg-gray-800 rounded p-2">
        No masks yet. Use auto detection or draw manually.
      </div>
      
      <div v-else class="space-y-1 max-h-32 overflow-y-auto">
        <div
          v-for="mask in store.masks"
          :key="mask.region_id"
          class="flex items-center justify-between bg-gray-800 rounded px-2 py-1 text-xs"
        >
          <span class="text-gray-300">
            {{ mask.source === 'auto' ? '🤖' : '✏️' }}
            F{{ mask.start_frame }}-{{ mask.end_frame }}
          </span>
          <button
            class="text-red-400 hover:text-red-300 ml-2"
            @click="store.deleteMask(mask.region_id)"
          >
            ✕
          </button>
        </div>
      </div>
    </div>
    
    <!-- Processing Section -->
    <div class="border-t border-gray-700 pt-3">
      <h3 class="text-xs font-medium text-gray-400 uppercase mb-2">Process</h3>
      
      <div class="space-y-2">
        <select v-model="inpaintModel" class="w-full bg-gray-800 text-white text-xs px-2 py-1.5 rounded border border-gray-600">
          <option value="lama">LaMa (Fast)</option>
          <option value="propainter">ProPainter (Better)</option>
        </select>
        
        <label class="flex items-center gap-2 text-xs text-gray-400">
          <input v-model="useFp16" type="checkbox" class="rounded" />
          FP16 (less memory)
        </label>
        
        <label class="flex items-center gap-2 text-xs text-gray-400">
          <input v-model="keepAudio" type="checkbox" class="rounded" />
          Keep Audio
        </label>
        
        <button
          class="w-full bg-green-600 hover:bg-green-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white text-xs py-2 rounded"
          :disabled="!canProcess"
          @click="runProcessing"
        >
          {{ store.isProcessing ? `Processing ${store.processingProgress}%` : '🚀 Process Video' }}
        </button>
        
        <!-- Progress -->
        <div v-if="store.isProcessing" class="w-full bg-gray-700 rounded-full h-1.5">
          <div
            class="bg-green-500 h-1.5 rounded-full transition-all"
            :style="{ width: `${store.processingProgress}%` }"
          />
        </div>
        
        <!-- Download -->
        <button
          v-if="store.processingProgress === 100"
          class="w-full bg-blue-600 hover:bg-blue-700 text-white text-xs py-2 rounded"
          @click="downloadResult"
        >
          ⬇️ Download Result
        </button>
      </div>
    </div>
    
    <!-- Reset -->
    <div class="border-t border-gray-700 pt-3">
      <button
        class="w-full bg-red-600 hover:bg-red-700 text-white text-xs py-2 rounded"
        @click="resetAll"
      >
        🔄 New Video
      </button>
    </div>
  </div>
</template>
