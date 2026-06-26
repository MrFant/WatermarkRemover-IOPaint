import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 300000, // 5 minutes for video processing
})

export interface VideoInfo {
  session_id: string
  filename: string
  fps: number
  width: number
  height: number
  total_frames: number
  duration: number
}

export interface DetectionResult {
  frame_index: number
  confidence: number
  bbox: [number, number, number, number]
  mask: string
}

export interface MaskRegion {
  region_id: string
  start_frame: number
  end_frame: number
  source: string
  label: string
  confidence: number
  mask_data: string
}

export interface ProcessResult {
  status: string
  output_path: string
  total_frames: number
  processed_frames: number
  processing_time: number
}

export interface ProgressEvent {
  progress: number
  message: string
  status?: 'completed' | 'failed'
}

export const videoApi = {
  async uploadVideo(file: File): Promise<VideoInfo> {
    const formData = new FormData()
    formData.append('file', file)
    const { data } = await api.post<VideoInfo>('/video/upload', formData)
    return data
  },

  async getFrame(sessionId: string, frameIndex: number): Promise<string> {
    const { data } = await api.get<{ frame_index: number; image: string }>(
      `/video/${sessionId}/frame/${frameIndex}/base64`
    )
    return data.image
  },

  async detectWatermarks(
    sessionId: string,
    strategy: string = 'periodic',
    interval: number = 30
  ): Promise<{ detections: DetectionResult[]; total: number }> {
    const { data } = await api.post(`/video/${sessionId}/detect`, {
      strategy,
      interval,
    })
    return data
  },

  async addMask(
    sessionId: string,
    startFrame: number,
    endFrame: number,
    maskBase64: string,
    label: string = ''
  ): Promise<{ region_id: string }> {
    const { data } = await api.post(`/video/${sessionId}/mask`, {
      start_frame: startFrame,
      end_frame: endFrame,
      mask_base64: maskBase64,
      label,
    })
    return data
  },

  async deleteMask(sessionId: string, regionId: string): Promise<void> {
    await api.delete(`/video/${sessionId}/mask/${regionId}`)
  },

  async listMasks(sessionId: string): Promise<{ masks: MaskRegion[] }> {
    const { data } = await api.get(`/video/${sessionId}/masks`)
    return data
  },

  async processVideo(
    sessionId: string,
    model: string = 'propainter',
    fp16: boolean = false,
    resizeRatio: number = 1.0,
    keepAudio: boolean = true
  ): Promise<{ status: string; session_id: string }> {
    const { data } = await api.post(`/video/${sessionId}/process`, {
      model,
      fp16,
      resize_ratio: resizeRatio,
      keep_audio: keepAudio,
    })
    return data
  },

  async getStatus(sessionId: string): Promise<{
    is_processing: boolean
    progress: number
    message: string
    has_output: boolean
  }> {
    const { data } = await api.get(`/video/${sessionId}/status`)
    return data
  },

  subscribeToProgress(
    sessionId: string,
    onProgress: (event: ProgressEvent) => void
  ): EventSource {
    const eventSource = new EventSource(`/api/video/${sessionId}/progress`)
    
    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as ProgressEvent
        onProgress(data)
      } catch (e) {
        console.error('Failed to parse progress event:', e)
      }
    }
    
    eventSource.onerror = (error) => {
      console.error('SSE error:', error)
      eventSource.close()
    }
    
    return eventSource
  },

  async downloadResult(sessionId: string): Promise<void> {
    const response = await api.get(`/video/${sessionId}/download`, {
      responseType: 'blob',
    })
    
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `watermark_removed_${sessionId}.mp4`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  async deleteSession(sessionId: string): Promise<void> {
    await api.delete(`/video/${sessionId}`)
  },
}
