<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useVideoStore } from '../stores/video'

const props = defineProps<{
  tool: 'select' | 'rect' | 'brush' | 'eraser'
}>()

const store = useVideoStore()
const canvasRef = ref<HTMLCanvasElement | null>(null)
const containerRef = ref<HTMLDivElement | null>(null)
const ctx = ref<CanvasRenderingContext2D | null>(null)

const isDrawing = ref(false)
const startX = ref(0)
const startY = ref(0)
const lastX = ref(0)
const lastY = ref(0)
const brushSize = ref(20)

// Store drawn paths for redrawing on frame change
interface DrawnPath {
  type: 'rect' | 'brush' | 'eraser'
  x1: number
  y1: number
  x2: number
  y2: number
  size: number
}

const currentPaths = ref<DrawnPath[]>([])

onMounted(() => {
  if (canvasRef.value) {
    ctx.value = canvasRef.value.getContext('2d')
  }
  resizeCanvas()
  window.addEventListener('resize', resizeCanvas)
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCanvas)
})

watch(() => props.tool, () => {
  if (props.tool === 'select') {
    clearCanvas()
  } else {
    redrawPaths()
  }
})

watch(() => store.currentFrame, async () => {
  currentPaths.value = []
  await nextTick()
  clearCanvas()
  drawExistingMaskOverlay()
})

async function resizeCanvas() {
  if (!canvasRef.value || !containerRef.value) return
  canvasRef.value.width = containerRef.value.clientWidth
  canvasRef.value.height = containerRef.value.clientHeight
}

function getCanvasCoords(e: MouseEvent): { x: number; y: number } {
  if (!canvasRef.value) return { x: 0, y: 0 }
  const rect = canvasRef.value.getBoundingClientRect()
  return {
    x: e.clientX - rect.left,
    y: e.clientY - rect.top,
  }
}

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
    currentPaths.value.push({
      type: props.tool,
      x1: coords.x, y1: coords.y,
      x2: coords.x, y2: coords.y,
      size: brushSize.value,
    })
  }
}

function handleMouseMove(e: MouseEvent) {
  if (!isDrawing.value) return

  const coords = getCanvasCoords(e)

  if (props.tool === 'rect') {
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
    const x = Math.min(startX.value, coords.x)
    const y = Math.min(startY.value, coords.y)
    const w = Math.abs(coords.x - startX.value)
    const h = Math.abs(coords.y - startY.value)
    if (w > 2 && h > 2) {
      currentPaths.value.push({
        type: 'rect',
        x1: x, y1: y,
        x2: x + w, y2: y + h,
        size: 0,
      })
    }
    drawRect(coords.x, coords.y)
  }

  isDrawing.value = false
}

function drawBrush(x: number, y: number) {
  if (!ctx.value) return
  ctx.value.beginPath()
  ctx.value.arc(x, y, brushSize.value / 2, 0, Math.PI * 2)
  ctx.value.fillStyle = 'rgba(239, 68, 68, 0.5)'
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
  redrawPaths()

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

function redrawPaths() {
  if (!ctx.value || !canvasRef.value) return
  ctx.value.clearRect(0, 0, canvasRef.value.width, canvasRef.value.height)

  for (const p of currentPaths.value) {
    if (p.type === 'rect') {
      ctx.value.fillStyle = 'rgba(239, 68, 68, 0.5)'
      ctx.value.fillRect(p.x1, p.y1, p.x2 - p.x1, p.y2 - p.y1)
    } else if (p.type === 'brush') {
      ctx.value.beginPath()
      ctx.value.moveTo(p.x1, p.y1)
      ctx.value.lineTo(p.x2, p.y2)
      ctx.value.strokeStyle = 'rgba(239, 68, 68, 0.5)'
      ctx.value.lineWidth = p.size
      ctx.value.lineCap = 'round'
      ctx.value.lineJoin = 'round'
      ctx.value.stroke()
    }
  }
}

function clearCanvas() {
  if (!ctx.value || !canvasRef.value) return
  ctx.value.clearRect(0, 0, canvasRef.value.width, canvasRef.value.height)
}

function drawExistingMaskOverlay() {
  if (!canvasRef.value || !store.session) return

  const existingMask = store.masks.find(m => {
    return m.source === 'manual' &&
      store.currentFrame >= m.start_frame &&
      store.currentFrame <= m.end_frame
  })

  if (!existingMask) return

  const tempImg = new Image()
  tempImg.onload = () => {
    if (!ctx.value || !canvasRef.value) return
    ctx.value.save()
    ctx.value.globalAlpha = 0.4
    ctx.value.drawImage(tempImg, 0, 0, canvasRef.value.width, canvasRef.value.height)
    ctx.value.restore()
  }
  tempImg.src = existingMask.mask_data || ''
}

function getMaskBase64(): string {
  if (!canvasRef.value || !store.session) return ''

  const videoW = store.session.width
  const videoH = store.session.height
  const canvasW = canvasRef.value.width
  const canvasH = canvasRef.value.height

  const tempCanvas = document.createElement('canvas')
  tempCanvas.width = videoW
  tempCanvas.height = videoH
  const tempCtx = tempCanvas.getContext('2d')
  if (!tempCtx) return ''

  tempCtx.fillStyle = 'black'
  tempCtx.fillRect(0, 0, videoW, videoH)

  const scaleX = videoW / canvasW
  const scaleY = videoH / canvasH

  for (const p of currentPaths.value) {
    if (p.type === 'rect') {
      tempCtx.fillStyle = 'white'
      tempCtx.fillRect(
        p.x1 * scaleX,
        p.y1 * scaleY,
        (p.x2 - p.x1) * scaleX,
        (p.y2 - p.y1) * scaleY
      )
    } else if (p.type === 'brush') {
      tempCtx.beginPath()
      tempCtx.moveTo(p.x1 * scaleX, p.y1 * scaleY)
      tempCtx.lineTo(p.x2 * scaleX, p.y2 * scaleY)
      tempCtx.strokeStyle = 'white'
      tempCtx.lineWidth = p.size * Math.max(scaleX, scaleY)
      tempCtx.lineCap = 'round'
      tempCtx.lineJoin = 'round'
      tempCtx.stroke()
    }
  }

    const dataUrl = tempCanvas.toDataURL('image/png')
  const commaIndex = dataUrl.indexOf(',')
  if (commaIndex < 0) return ''
  return dataUrl.substring(commaIndex + 1)
}

async function saveMask() {
  if (currentPaths.value.length === 0) return

  const maskBase64 = getMaskBase64()
  if (!maskBase64) return

  await store.addManualMask(
    store.currentFrame,
    store.currentFrame,
    maskBase64,
    'manual'
  )

  currentPaths.value = []
  clearCanvas()
  drawExistingMaskOverlay()
}

defineExpose({
  clearCanvas,
  getMaskBase64,
  saveMask,
  resizeCanvas,
})
</script>

<template>
  <div ref="containerRef" class="absolute inset-0 z-20">
    <canvas
      ref="canvasRef"
      class="absolute inset-0"
      :class="{
        'cursor-crosshair': tool === 'rect',
        'cursor-cell': tool === 'brush' || tool === 'eraser',
        'pointer-events-none': tool === 'select',
      }"
      @mousedown="handleMouseDown"
      @mousemove="handleMouseMove"
      @mouseup="handleMouseUp"
      @mouseleave="handleMouseUp"
    />

    <!-- Brush size control -->
    <div
      v-if="tool === 'brush' || tool === 'eraser'"
      class="absolute top-4 left-4 bg-gray-900/90 rounded-lg p-3 flex flex-col gap-2 z-30"
    >
      <label class="text-xs text-gray-400">Brush: {{ brushSize }}px</label>
      <input
        v-model.number="brushSize"
        type="range"
        min="5"
        max="100"
        class="w-32"
      />
    </div>

    <!-- Save button for manual tools -->
    <div
      v-if="tool !== 'select'"
      class="absolute top-4 right-4 z-30"
    >
      <button
        class="px-3 py-1.5 bg-green-600 hover:bg-green-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white text-xs rounded"
        :disabled="currentPaths.length === 0"
        @click="saveMask"
      >
        Save Mask ({{ currentPaths.length }})
      </button>
    </div>
  </div>
</template>
