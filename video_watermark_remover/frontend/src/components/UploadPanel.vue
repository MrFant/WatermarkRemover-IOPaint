<script setup lang="ts">
import { ref } from 'vue'
import { useVideoStore } from '../stores/video'

const store = useVideoStore()
const isDragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

function handleDragOver(e: DragEvent) {
  e.preventDefault()
  isDragging.value = true
}

function handleDragLeave() {
  isDragging.value = false
}

async function handleDrop(e: DragEvent) {
  e.preventDefault()
  isDragging.value = false
  
  const files = e.dataTransfer?.files
  if (files && files.length > 0) {
    await uploadFile(files[0])
  }
}

function handleFileSelect(e: Event) {
  const input = e.target as HTMLInputElement
  if (input.files && input.files.length > 0) {
    uploadFile(input.files[0])
  }
}

async function uploadFile(file: File) {
  const allowedTypes = ['video/mp4', 'video/avi', 'video/quicktime', 'video/x-matroska']
  if (!allowedTypes.includes(file.type) && !file.name.match(/\.(mp4|avi|mov|mkv|wmv)$/i)) {
    store.error = 'Unsupported file type. Please upload MP4, AVI, MOV, MKV, or WMV.'
    return
  }
  
  try {
    await store.uploadVideo(file)
  } catch (e) {
    // Error is handled in store
  }
}

function openFilePicker() {
  fileInput.value?.click()
}
</script>

<template>
  <div
    class="w-[600px] h-[400px] border-2 border-dashed rounded-2xl flex flex-col items-center justify-center gap-6 transition-colors"
    :class="isDragging ? 'border-blue-500 bg-blue-500/10' : 'border-gray-600 hover:border-gray-500'"
    @dragover="handleDragOver"
    @dragleave="handleDragLeave"
    @drop="handleDrop"
  >
    <div v-if="store.isUploading" class="flex flex-col items-center gap-4">
      <div class="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
      <p class="text-gray-400">Uploading video...</p>
    </div>
    
    <template v-else>
      <div class="text-6xl">📹</div>
      <div class="text-center">
        <p class="text-lg font-medium">Drop your video here</p>
        <p class="text-sm text-gray-400 mt-1">or click to browse</p>
      </div>
      <button class="btn btn-primary" @click="openFilePicker">
        Select Video
      </button>
      <p class="text-xs text-gray-500">
        Supports MP4, AVI, MOV, MKV, WMV
      </p>
    </template>
    
    <input
      ref="fileInput"
      type="file"
      accept="video/*"
      class="hidden"
      @change="handleFileSelect"
    />
  </div>
</template>
