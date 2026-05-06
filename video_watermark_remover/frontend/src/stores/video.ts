import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { videoApi, type VideoInfo, type DetectionResult, type MaskRegion } from '../api'

export const useVideoStore = defineStore('video', () => {
  // State
  const session = ref<VideoInfo | null>(null)
  const currentFrame = ref<number>(0)
  const currentFrameImage = ref<string>('')
  const isPlaying = ref<boolean>(false)
  const playbackSpeed = ref<number>(1)
  
  const detections = ref<DetectionResult[]>([])
  const masks = ref<MaskRegion[]>([])
  
  const isUploading = ref<boolean>(false)
  const isDetecting = ref<boolean>(false)
  const isProcessing = ref<boolean>(false)
  const processingProgress = ref<number>(0)
  
  const error = ref<string>('')
  
  // Computed
  const sessionId = computed(() => session.value?.session_id ?? null)
  const totalFrames = computed(() => session.value?.total_frames ?? 0)
  const fps = computed(() => session.value?.fps ?? 30)
  const duration = computed(() => session.value?.duration ?? 0)
  
  const currentTime = computed(() => currentFrame.value / fps.value)
  const progress = computed(() => 
    totalFrames.value > 0 ? (currentFrame.value / totalFrames.value) * 100 : 0
  )
  
  // Actions
  async function uploadVideo(file: File) {
    isUploading.value = true
    error.value = ''
    
    try {
      session.value = await videoApi.uploadVideo(file)
      currentFrame.value = 0
      detections.value = []
      masks.value = []
      
      // Load first frame
      await loadFrame(0)
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Upload failed'
      throw e
    } finally {
      isUploading.value = false
    }
  }
  
  async function loadFrame(frameIndex: number) {
    if (!sessionId.value) return
    
    try {
      currentFrameImage.value = await videoApi.getFrame(sessionId.value, frameIndex)
      currentFrame.value = frameIndex
    } catch (e: any) {
      console.error('Failed to load frame:', e)
    }
  }
  
  async function seekTo(time: number) {
    const frameIndex = Math.floor(time * fps.value)
    await loadFrame(Math.min(frameIndex, totalFrames.value - 1))
  }
  
  async function nextFrame() {
    if (currentFrame.value < totalFrames.value - 1) {
      await loadFrame(currentFrame.value + 1)
    }
  }
  
  async function prevFrame() {
    if (currentFrame.value > 0) {
      await loadFrame(currentFrame.value - 1)
    }
  }
  
  async function detectWatermarks(strategy: string = 'periodic', interval: number = 30) {
    if (!sessionId.value) return
    
    isDetecting.value = true
    error.value = ''
    
    try {
      const result = await videoApi.detectWatermarks(sessionId.value, strategy, interval)
      detections.value = result.detections
      
      // Refresh masks list
      await refreshMasks()
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Detection failed'
      throw e
    } finally {
      isDetecting.value = false
    }
  }
  
  async function addManualMask(
    startFrame: number,
    endFrame: number,
    maskBase64: string,
    label: string = ''
  ) {
    if (!sessionId.value) return
    
    try {
      await videoApi.addMask(sessionId.value, startFrame, endFrame, maskBase64, label)
      await refreshMasks()
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Failed to add mask'
      throw e
    }
  }
  
  async function deleteMask(regionId: string) {
    if (!sessionId.value) return
    
    try {
      await videoApi.deleteMask(sessionId.value, regionId)
      await refreshMasks()
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Failed to delete mask'
      throw e
    }
  }
  
  async function refreshMasks() {
    if (!sessionId.value) return
    
    try {
      const result = await videoApi.listMasks(sessionId.value)
      masks.value = result.masks
    } catch (e: any) {
      console.error('Failed to refresh masks:', e)
    }
  }
  
  async function processVideo(
    model: string = 'propainter',
    fp16: boolean = false,
    resizeRatio: number = 1.0,
    keepAudio: boolean = true
  ) {
    if (!sessionId.value) return
    
    isProcessing.value = true
    processingProgress.value = 0
    error.value = ''
    
    try {
      // Simulate progress (real progress would need WebSocket)
      const progressInterval = setInterval(() => {
        if (processingProgress.value < 90) {
          processingProgress.value += 5
        }
      }, 1000)
      
      const result = await videoApi.processVideo(
        sessionId.value,
        model,
        fp16,
        resizeRatio,
        keepAudio
      )
      
      clearInterval(progressInterval)
      processingProgress.value = 100
      
      return result
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Processing failed'
      throw e
    } finally {
      isProcessing.value = false
    }
  }
  
  async function downloadResult() {
    if (!sessionId.value) return
    
    try {
      await videoApi.downloadResult(sessionId.value)
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message || 'Download failed'
      throw e
    }
  }
  
  function reset() {
    session.value = null
    currentFrame.value = 0
    currentFrameImage.value = ''
    detections.value = []
    masks.value = []
    error.value = ''
    isProcessing.value = false
    processingProgress.value = 0
  }
  
  return {
    // State
    session,
    currentFrame,
    currentFrameImage,
    isPlaying,
    playbackSpeed,
    detections,
    masks,
    isUploading,
    isDetecting,
    isProcessing,
    processingProgress,
    error,
    
    // Computed
    sessionId,
    totalFrames,
    fps,
    duration,
    currentTime,
    progress,
    
    // Actions
    uploadVideo,
    loadFrame,
    seekTo,
    nextFrame,
    prevFrame,
    detectWatermarks,
    addManualMask,
    deleteMask,
    refreshMasks,
    processVideo,
    downloadResult,
    reset,
  }
})
