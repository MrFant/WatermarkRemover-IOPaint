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
  const successMessage = ref<string>('')
  
  // Playback control
  let playbackTimer: number | null = null
  let isLoadingFrame = false
  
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
    successMessage.value = ''
    
    try {
      console.log('Uploading video:', file.name)
      session.value = await videoApi.uploadVideo(file)
      currentFrame.value = 0
      detections.value = []
      masks.value = []
      
      console.log('Video uploaded, session:', session.value.session_id)
      
      // Load first frame
      await loadFrame(0)
      successMessage.value = 'Video uploaded successfully'
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Upload failed'
      error.value = msg
      console.error('Upload error:', e)
      throw e
    } finally {
      isUploading.value = false
    }
  }
  
  async function loadFrame(frameIndex: number) {
    if (!sessionId.value || isLoadingFrame) return
    
    isLoadingFrame = true
    
    try {
      const imageData = await videoApi.getFrame(sessionId.value, frameIndex)
      currentFrameImage.value = imageData
      currentFrame.value = frameIndex
    } catch (e: any) {
      console.error('Failed to load frame:', e)
    } finally {
      isLoadingFrame = false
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
  
  function startPlayback() {
    if (playbackTimer) return
    
    isPlaying.value = true
    const interval = Math.max(1000 / (fps.value * playbackSpeed.value), 33) // Min 33ms = ~30fps
    
    playbackTimer = window.setInterval(async () => {
      if (isLoadingFrame) return
      
      if (currentFrame.value >= totalFrames.value - 1) {
        stopPlayback()
        return
      }
      
      await loadFrame(currentFrame.value + 1)
    }, interval)
  }
  
  function stopPlayback() {
    if (playbackTimer) {
      clearInterval(playbackTimer)
      playbackTimer = null
    }
    isPlaying.value = false
  }
  
  function togglePlayback() {
    if (isPlaying.value) {
      stopPlayback()
    } else {
      startPlayback()
    }
  }
  
  async function detectWatermarks(strategy: string = 'periodic', interval: number = 30) {
    if (!sessionId.value) {
      error.value = 'Please upload a video first'
      return
    }
    
    isDetecting.value = true
    error.value = ''
    successMessage.value = ''
    
    console.log(`Starting detection: strategy=${strategy}, interval=${interval}`)
    
    try {
      const result = await videoApi.detectWatermarks(sessionId.value, strategy, interval)
      console.log('Detection result:', result)
      detections.value = result.detections
      
      // Refresh masks
      await refreshMasks()
      
      successMessage.value = `Found ${result.total} watermark(s)`
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Detection failed'
      error.value = msg
      console.error('Detection error:', e)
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
    if (!sessionId.value) {
      error.value = 'Please upload a video first'
      return
    }
    
    try {
      await videoApi.addMask(sessionId.value, startFrame, endFrame, maskBase64, label)
      await refreshMasks()
      successMessage.value = 'Mask added'
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Failed to add mask'
      error.value = msg
      console.error('Add mask error:', e)
    }
  }
  
  async function deleteMask(regionId: string) {
    if (!sessionId.value) return
    
    try {
      await videoApi.deleteMask(sessionId.value, regionId)
      await refreshMasks()
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Failed to delete mask'
      error.value = msg
      console.error('Delete mask error:', e)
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
    if (!sessionId.value) {
      error.value = 'Please upload a video first'
      return
    }
    
    if (masks.value.length === 0) {
      error.value = 'No masks defined. Please detect or add masks first.'
      return
    }
    
    isProcessing.value = true
    processingProgress.value = 0
    error.value = ''
    successMessage.value = ''
    
    console.log('Starting video processing...')
    
    // Subscribe to progress via SSE
    let eventSource: EventSource | null = null
    
    try {
      // Start processing
      const result = await videoApi.processVideo(
        sessionId.value,
        model,
        fp16,
        resizeRatio,
        keepAudio
      )
      
      console.log('Processing started:', result)
      
      // Subscribe to progress updates
      eventSource = videoApi.subscribeToProgress(sessionId.value, (event) => {
        console.log('Progress update:', event)
        
        if (event.progress >= 0) {
          processingProgress.value = event.progress
        }
        
        if (event.status === 'completed') {
          processingProgress.value = 100
          successMessage.value = 'Processing complete!'
          if (eventSource) {
            eventSource.close()
            eventSource = null
          }
        } else if (event.status === 'failed') {
          error.value = event.message || 'Processing failed'
          if (eventSource) {
            eventSource.close()
            eventSource = null
          }
        }
      })
      
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Processing failed'
      error.value = msg
      console.error('Processing error:', e)
    } finally {
      isProcessing.value = false
      if (eventSource) {
        eventSource.close()
      }
    }
  }
  
  async function downloadResult() {
    if (!sessionId.value) {
      error.value = 'No session'
      return
    }
    
    try {
      await videoApi.downloadResult(sessionId.value)
      successMessage.value = 'Download started'
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Download failed'
      error.value = msg
      console.error('Download error:', e)
    }
  }
  
  function reset() {
    stopPlayback()
    session.value = null
    currentFrame.value = 0
    currentFrameImage.value = ''
    detections.value = []
    masks.value = []
    error.value = ''
    successMessage.value = ''
    isProcessing.value = false
    processingProgress.value = 0
  }
  
  function clearMessages() {
    error.value = ''
    successMessage.value = ''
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
    successMessage,
    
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
    startPlayback,
    stopPlayback,
    togglePlayback,
    detectWatermarks,
    addManualMask,
    deleteMask,
    refreshMasks,
    processVideo,
    downloadResult,
    reset,
    clearMessages,
  }
})
