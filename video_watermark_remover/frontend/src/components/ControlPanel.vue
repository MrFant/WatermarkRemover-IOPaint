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
const inpaintModel = ref('propainter')
const useFp16 = ref(false)
const resizeRatio = ref(1.0)
const keepAudio = ref(true)

// Computed
const hasMasks = computed(() => store.masks.length > 0)
const hasDetections = computed(() => store.detections.length > 0)

// Tools
const tools = [
  { id: 'select', icon: '👆', label: 'Select' },
  { id: 'rect', icon: '⬜', label: 'Rectangle' },
  { id: 'brush', icon: '🖌️', label: 'Brush' },
  { id: 'eraser', icon: '🧹', label: 'Eraser' },
] as const

// Actions
async function runDetection() {
  await store.detectWatermarks(detectionStrategy.value, detectionInterval.value)
}

async function runProcessing() {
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
  <div class="flex flex-col gap-4 h-full overflow-y-auto">
    <!-- Tools Section -->
    <div>
      <h3 class="text-sm font-medium text-gray-400 mb-2">Tools</h3>
      <div class="grid grid-cols-2 gap-2">
        <button
          v-for="t in tools"
          :key="t.id"
          class="btn text-sm flex items-center justify-center gap-1"
          :class="tool === t.id ? 'btn-primary' : 'btn-secondary'"
          @click="emit('update:tool', t.id)"
        >
          <span>{{ t.icon }}</span>
          <span>{{ t.label }}</span>
        </button>
      </div>
    </div>
    
    <!-- Save Mask Button -->
    <div v-if="tool !== 'select'">
      <button
        class="btn btn-success w-full text-sm"
        @click="$emit('saveMask')"
      >
        💾 Save Mask
      </button>
    </div>
    
    <!-- Detection Section -->
    <div class="border-t border-gray-700 pt-4">
      <h3 class="text-sm font-medium text-gray-400 mb-2">Auto Detection</h3>
      
      <div class="space-y-3">
        <div>
          <label class="text-xs text-gray-500">Strategy</label>
          <select v-model="detectionStrategy" class="select text-sm">
            <option value="first_frame">First Frame</option>
            <option value="periodic">Periodic</option>
            <option value="scene_change">Scene Change</option>
            <option value="difference">Difference</option>
          </select>
        </div>
        
        <div v-if="detectionStrategy === 'periodic'">
          <label class="text-xs text-gray-500">Interval (frames)</label>
          <input
            v-model.number="detectionInterval"
            type="number"
            min="1"
            max="300"
            class="input text-sm"
          />
        </div>
        
        <button
          class="btn btn-primary w-full text-sm"
          :disabled="store.isDetecting"
          @click="runDetection"
        >
          <span v-if="store.isDetecting">Detecting...</span>
          <span v-else>🔍 Detect Watermarks</span>
        </button>
      </div>
    </div>
    
    <!-- Masks Section -->
    <div class="border-t border-gray-700 pt-4">
      <h3 class="text-sm font-medium text-gray-400 mb-2">
        Masks ({{ store.masks.length }})
      </h3>
      
      <div v-if="store.masks.length === 0" class="text-xs text-gray-500">
        No masks yet. Use detection or manual tools.
      </div>
      
      <div v-else class="space-y-2 max-h-48 overflow-y-auto">
        <div
          v-for="mask in store.masks"
          :key="mask.region_id"
          class="flex items-center justify-between bg-gray-800 rounded p-2 text-xs"
        >
          <div>
            <div class="text-white">
              {{ mask.source === 'auto' ? '🤖' : '✏️' }}
              Frame {{ mask.start_frame }}-{{ mask.end_frame }}
            </div>
            <div class="text-gray-500">
              {{ mask.source }}
              <span v-if="mask.confidence < 1">
                ({{ (mask.confidence * 100).toFixed(0) }}%)
              </span>
            </div>
          </div>
          <button
            class="text-red-400 hover:text-red-300"
            @click="store.deleteMask(mask.region_id)"
          >
            ✕
          </button>
        </div>
      </div>
    </div>
    
    <!-- Processing Section -->
    <div class="border-t border-gray-700 pt-4">
      <h3 class="text-sm font-medium text-gray-400 mb-2">Processing</h3>
      
      <div class="space-y-3">
        <div>
          <label class="text-xs text-gray-500">Model</label>
          <select v-model="inpaintModel" class="select text-sm">
            <option value="propainter">ProPainter</option>
            <option value="lama">LaMa</option>
          </select>
        </div>
        
        <div>
          <label class="flex items-center gap-2 text-xs text-gray-500">
            <input v-model="useFp16" type="checkbox" class="rounded" />
            FP16 (faster, less memory)
          </label>
        </div>
        
        <div>
          <label class="text-xs text-gray-500">Resize Ratio</label>
          <input
            v-model.number="resizeRatio"
            type="range"
            min="0.25"
            max="1"
            step="0.25"
            class="w-full"
          />
          <span class="text-xs text-gray-400">{{ resizeRatio }}x</span>
        </div>
        
        <div>
          <label class="flex items-center gap-2 text-xs text-gray-500">
            <input v-model="keepAudio" type="checkbox" class="rounded" />
            Keep Audio
          </label>
        </div>
        
        <button
          class="btn btn-success w-full text-sm"
          :disabled="store.isProcessing || !hasMasks"
          @click="runProcessing"
        >
          <span v-if="store.isProcessing">
            Processing... {{ store.processingProgress }}%
          </span>
          <span v-else>🚀 Process Video</span>
        </button>
        
        <!-- Progress bar -->
        <div v-if="store.isProcessing" class="w-full bg-gray-700 rounded-full h-2">
          <div
            class="bg-green-500 h-2 rounded-full transition-all duration-300"
            :style="{ width: `${store.processingProgress}%` }"
          />
        </div>
      </div>
    </div>
    
    <!-- Download Section -->
    <div v-if="store.processingProgress === 100" class="border-t border-gray-700 pt-4">
      <button
        class="btn btn-primary w-full text-sm"
        @click="downloadResult"
      >
        ⬇️ Download Result
      </button>
    </div>
    
    <!-- Reset -->
    <div class="border-t border-gray-700 pt-4 mt-auto">
      <button
        class="btn btn-danger w-full text-sm"
        @click="resetAll"
      >
        🔄 New Video
      </button>
    </div>
  </div>
</template>
