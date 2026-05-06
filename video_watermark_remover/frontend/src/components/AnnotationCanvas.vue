<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { useVideoStore } from '../stores/video'

const props = defineProps<{
  tool: 'select' | 'rect' | 'brush' | 'eraser'
}>()

const store = useVideoStore()
const canvasRef = ref<HTMLCanvasElement | null>(null)
const ctx = ref<CanvasRenderingContext2D | null>(null)

// Drawing state
const isDrawing = ref(false)
const startX = ref(0)
const startY = ref(0)
const lastX = ref(0)
const lastY = ref(0)

// Brush settings
const brushSize = ref(20)

// Initialize canvas
onMounted(() => {
  if (canvasRef.value) {
    ctx.value = canvasRef.value.getContext('2d')
    resizeCanvas()
    window.addEventListener('resize', resizeCanvas)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCanvas)
})

function resizeCanvas() {
  if (!canvasRef.value) return
  
  const parent = canvasRef.value.parentElement
  if (!parent) return
  
  canvasRef.value.width = parent.clientWidth
  canvasRef.value.height = parent.clientHeight
  
  // Redraw if needed
  redrawCanvas()
}

function redrawCanvas() {
  // Canvas content is maintained automatically
}

// Get canvas coordinates
function getCanvasCoords(e: MouseEvent): { x: number; y: number } {
  if (!canvasRef.value) return { x: 0, y: 0 }
  
  const rect = canvasRef.value.getBoundingClientRect()
  return {
    x: e.clientX - rect.left,
    y: e.clientY - rect.top,
  }
}

// Mouse handlers
function handleMouseDown(e: MouseEvent) {
  if (props.tool === 'select') return
  
  const coords = getCanvasCoords(e)
  isDrawing.value = true
  startX.value = coords.x
  startY.value = coords.y
  lastX.value = coords.x
  lastY.value = coords.y
  
  if (props.tool === 'brush' || props.tool === 'eraser') {
    drawBrush(coords.x, coords.y)
  }
}

function handleMouseMove(e: MouseEvent) {
  if (!isDrawing.value) return
  
  const coords = getCanvasCoords(e)
  
  if (props.tool === 'rect') {
    // Preview rectangle
    drawRectPreview(coords.x, coords.y)
  } else if (props.tool === 'brush') {
    drawLine(lastX.value, lastY.value, coords.x, coords.y)
    lastX.value = coords.x
    lastY.value = coords.y
  } else if (props.tool === 'eraser') {
    eraseLine(lastX.value, lastY.value, coords.x, coords.y)
    lastX.value = coords.x
    lastY.value = coords.y
  }
}

function handleMouseUp(e: MouseEvent) {
  if (!isDrawing.value) return
  
  const coords = getCanvasCoords(e)
  
  if (props.tool === 'rect') {
    // Finalize rectangle
    drawRect(coords.x, coords.y)
  }
  
  isDrawing.value = false
}

// Drawing functions
function drawBrush(x: number, y: number) {
  if (!ctx.value) return
  
  ctx.value.beginPath()
  ctx.value.arc(x, y, brushSize.value / 2, 0, Math.PI * 2)
  ctx.value.fillStyle = 'rgba(239, 68, 68, 0.5)' // Red with transparency
  ctx.value.fill()
}

function drawLine(x1: number, y1: number, x2: number, y2: number) {
  if (!ctx.value) return
  
  ctx.value.beginPath()
  ctx.value.moveTo(x1, y1)
  ctx.value.lineTo(x2, y2)
  ctx.value.strokeStyle = 'rgba(239, 68, 68, 0.5)'
  ctx.value.lineWidth = brushSize.value
  ctx.value.lineCap = 'round'
  ctx.value.lineJoin = 'round'
  ctx.value.stroke()
}

function eraseLine(x1: number, y1: number, x2: number, y2: number) {
  if (!ctx.value) return
  
  ctx.value.save()
  ctx.value.globalCompositeOperation = 'destination-out'
  
  ctx.value.beginPath()
  ctx.value.moveTo(x1, y1)
  ctx.value.lineTo(x2, y2)
  ctx.value.strokeStyle = 'rgba(0, 0, 0, 1)'
  ctx.value.lineWidth = brushSize.value
  ctx.value.lineCap = 'round'
  ctx.value.lineJoin = 'round'
  ctx.value.stroke()
  
  ctx.value.restore()
}

function drawRectPreview(endX: number, endY: number) {
  if (!ctx.value || !canvasRef.value) return
  
  // Clear and redraw
  ctx.value.clearRect(0, 0, canvasRef.value.width, canvasRef.value.height)
  
  // Draw rectangle preview
  const x = Math.min(startX.value, endX)
  const y = Math.min(startY.value, endY)
  const w = Math.abs(endX - startX.value)
  const h = Math.abs(endY - startY.value)
  
  ctx.value.fillStyle = 'rgba(239, 68, 68, 0.3)'
  ctx.value.strokeStyle = 'rgba(239, 68, 68, 0.8)'
  ctx.value.lineWidth = 2
  ctx.value.fillRect(x, y, w, h)
  ctx.value.strokeRect(x, y, w, h)
}

function drawRect(endX: number, endY: number) {
  if (!ctx.value) return
  
  const x = Math.min(startX.value, endX)
  const y = Math.min(startY.value, endY)
  const w = Math.abs(endX - startX.value)
  const h = Math.abs(endY - startY.value)
  
  ctx.value.fillStyle = 'rgba(239, 68, 68, 0.5)'
  ctx.value.fillRect(x, y, w, h)
}

// Clear canvas
function clearCanvas() {
  if (!ctx.value || !canvasRef.value) return
  ctx.value.clearRect(0, 0, canvasRef.value.width, canvasRef.value.height)
}

// Get mask as base64
function getMaskBase64(): string {
  if (!canvasRef.value) return ''
  
  // Create a temporary canvas with mask only
  const tempCanvas = document.createElement('canvas')
  tempCanvas.width = store.session?.width || 1920
  tempCanvas.height = store.session?.height || 1080
  const tempCtx = tempCanvas.getContext('2d')
  
  if (!tempCtx) return ''
  
  // Fill with black
  tempCtx.fillStyle = 'black'
  tempCtx.fillRect(0, 0, tempCanvas.width, tempCanvas.height)
  
  // Draw mask in white
  tempCtx.fillStyle = 'white'
  // Scale and draw from annotation canvas
  const scaleX = tempCanvas.width / canvasRef.value.width
  const scaleY = tempCanvas.height / canvasRef.value.height
  tempCtx.scale(scaleX, scaleY)
  tempCtx.drawImage(canvasRef.value, 0, 0)
  
  return tempCanvas.toDataURL('image/png').split(',')[1]
}

// Save mask to store
async function saveMask() {
  const maskBase64 = getMaskBase64()
  if (!maskBase64) return
  
  // Use current frame or selection from timeline
  const startFrame = store.currentFrame
  const endFrame = store.currentFrame
  
  await store.addManualMask(startFrame, endFrame, maskBase64, 'manual')
  clearCanvas()
}

// Expose methods
defineExpose({
  clearCanvas,
  getMaskBase64,
  saveMask,
})
</script>

<template>
  <canvas
    ref="canvasRef"
    class="absolute inset-0 z-10"
    :class="{
      'cursor-crosshair': tool === 'rect',
      'cursor-cell': tool === 'brush' || tool === 'eraser',
      'cursor-default': tool === 'select',
    }"
    @mousedown="handleMouseDown"
    @mousemove="handleMouseMove"
    @mouseup="handleMouseUp"
    @mouseleave="handleMouseUp"
  />
  
  <!-- Brush size indicator -->
  <div
    v-if="tool === 'brush' || tool === 'eraser'"
    class="absolute bottom-20 left-4 bg-gray-900/90 rounded-lg p-3 flex flex-col gap-2"
  >
    <label class="text-xs text-gray-400">Brush Size</label>
    <input
      v-model.number="brushSize"
      type="range"
      min="5"
      max="100"
      class="w-32"
    />
    <span class="text-xs text-white text-center">{{ brushSize }}px</span>
  </div>
</template>
