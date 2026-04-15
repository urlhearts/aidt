<template>
  <main 
    class="canvas-container" 
    @drop="handleDrop" 
    @dragover.prevent
    @mousedown="handleMouseDown"
    @mousemove="handleMouseMove"
    @mouseup="handleMouseUp"
    @keydown.delete="handleDelete"
    @contextmenu.prevent="handleCanvasContextMenu"
    @wheel="handleCanvasWheel"
    tabindex="0"
    ref="canvasRef"
  >
    <!-- Context Menu -->
    <div 
      v-if="showContextMenu" 
      class="context-menu" 
      :style="{ top: contextMenuPos.y + 'px', left: contextMenuPos.x + 'px' }"
    >
      <template v-if="contextMenuType === 'element' || contextMenuType === 'line'">
        <div class="menu-item" @click="handleMenuAction('copy')" :class="{ disabled: !store.selectedIds.length }">复制</div>
        <div class="menu-item" @click="handleMenuAction('cut')" :class="{ disabled: !store.selectedIds.length }">剪切</div>
        <div class="menu-item" @click="handleMenuAction('paste')" :class="{ disabled: !store.clipboard }">粘贴</div>
        <div class="separator"></div>
        <div class="menu-item" @click="handleMenuAction('rotate90')" :class="{ disabled: !store.selectedIds.length }">旋转 90°</div>
        <div class="menu-item" @click="openSymbolSelector" v-if="contextMenuType === 'element'" :class="{ disabled: !store.selectedIds.length }">更改图形</div>
        <div class="menu-item" @click="handleMenuAction('delete')" :class="{ disabled: !store.selectedIds.length }">删除</div>
      </template>
      <template v-else-if="contextMenuType === 'background'">
        <div class="menu-item" @click="handleMenuAction('paste')" :class="{ disabled: !store.clipboard }">粘贴</div>
        <div class="separator"></div>
        <div class="menu-item" @click="triggerBgColorPicker">设置背景颜色</div>
      </template>
    </div>
    
    <!-- Hidden Color Picker -->
    <input 
      type="color" 
      ref="bgColorInput" 
      style="display: none" 
      @input="handleBgColorChange"
    >

    <svg 
      class="main-canvas"
      :width="store.canvasWidth * store.canvasScale" 
      :height="store.canvasHeight * store.canvasScale"
      :viewBox="`0 0 ${store.canvasWidth} ${store.canvasHeight}`"
      :style="{ backgroundColor: store.backgroundColor || '#ffffff' }"
    >
      <!-- Background Image -->
      <image 
        v-if="store.backgroundImage && store.backgroundImage !== ''" 
        :href="store.backgroundImage" 
        x="0" 
        y="0" 
        :width="store.canvasWidth" 
        :height="store.canvasHeight" 
        opacity="0.5"
      />
      <foreignObject 
        v-else-if="store.pages && store.pages.length > 0 && store.pages[store.currentPageIndex]?.is_vsd && store.elements.length === 0 && store.lines.length === 0 && store.texts.length === 0"
        x="0" 
        y="0" 
        :width="store.canvasWidth"
        :height="store.canvasHeight"
      >
         <div class="vsd-placeholder" style="width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; background: #f0f0f0;">
             <div class="vsd-message" style="text-align: center;">
                 <i class="fas fa-file-powerpoint" style="font-size: 48px; margin-bottom: 20px; color: #1976d2;"></i>
                 <h2>VSD/VSDX 图纸已加载</h2>
                 <p>该格式图纸主要用于直接导出为 XLSX 格式。</p>
                 <p>请点击上方“导出”按钮进行格式转换。</p>
             </div>
         </div>
      </foreignObject>

      <!-- Path Query Highlights -->
      <g v-if="store.mode === 'path-query' || store.foundPaths.length > 0" style="pointer-events: none;">
        <!-- Found Paths -->
        <template v-for="(path, pIndex) in store.foundPaths" :key="'path-'+pIndex">
          <template v-if="store.activePathIndex === -1 || store.activePathIndex === pIndex">
            <template v-for="id in path">
              <!-- Line Highlight -->
              <line 
                v-if="getLineById(id)" 
                :x1="getLineById(id).x1" 
                :y1="getLineById(id).y1" 
                :x2="getLineById(id).x2" 
                :y2="getLineById(id).y2" 
                stroke="#FFC107" 
                stroke-width="6" 
                opacity="0.7"
                stroke-linecap="round"
              />
              <!-- Element Highlight -->
              <rect 
                v-if="store.elements.find(e => e.id === id)"
                :x="store.elements.find(e => e.id === id).x - 5"
                :y="store.elements.find(e => e.id === id).y - 5"
                :width="store.elements.find(e => e.id === id).width + 10"
                :height="store.elements.find(e => e.id === id).height + 10"
                fill="none"
                stroke="#FFC107"
                stroke-width="4"
                stroke-dasharray="4,4"
              />
            </template>
          </template>
        </template>

        <!-- Start Node Highlight -->
        <rect 
          v-if="startNodeElement"
          :x="startNodeElement.x - 5"
          :y="startNodeElement.y - 5"
          :width="startNodeElement.width + 10"
          :height="startNodeElement.height + 10"
          fill="none"
          stroke="#4CAF50"
          stroke-width="4"
          stroke-dasharray="8,4"
        />

        <!-- End Node Highlight -->
        <rect 
          v-if="endNodeElement"
          :x="endNodeElement.x - 5"
          :y="endNodeElement.y - 5"
          :width="endNodeElement.width + 10"
          :height="endNodeElement.height + 10"
          fill="none"
          stroke="#F44336"
          stroke-width="4"
          stroke-dasharray="8,4"
        />
      </g>

      <!-- Grid (Optional) -->
      <defs>
        <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#f0f0f0" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#grid)" v-if="!isExporting" />
      <rect width="100%" height="100%" :fill="store.backgroundColor || '#ffffff'" v-else />

      <!-- Lines -->
      <g 
        v-for="line in store.lines" 
        :key="line.id"
        @mousedown="handleLineMouseDown($event, line)"
        @contextmenu.prevent.stop="handleLineContextMenu($event, line)"
      >
        <!-- Highlight/Glow if selected -->
        <line 
          v-if="store.selectedIds.includes(line.id) && (!activeLineHandle || activeLineHandle.id !== line.id || snapPoint)"
          :x1="line.x1" 
          :y1="line.y1" 
          :x2="line.x2" 
          :y2="line.y2" 
          :stroke="line.stroke || '#42b983'" 
          :stroke-width="(line.strokeWidth || 2) + 4" 
          opacity="0.5"
          stroke-linecap="round"
          style="pointer-events: none"
        />

        <!-- Transparent Hit Area -->
        <line 
          :x1="line.x1" 
          :y1="line.y1" 
          :x2="line.x2" 
          :y2="line.y2" 
          stroke="transparent" 
          stroke-width="15" 
          style="cursor: pointer"
        />
        <!-- Visible Line (Multi-segment / Polyline) -->
        <polyline 
          v-if="line.points && line.points.length > 0"
          :points="line.points.join(' ')"
          :stroke="line.stroke || 'black'"
          :stroke-width="line.strokeWidth || 2" 
          :stroke-dasharray="line.strokeDasharray || '0'"
          fill="none"
          style="pointer-events: none"
        />
        <!-- Visible Line (Straight) -->
        <line 
          v-else
          :x1="line.x1" 
          :y1="line.y1" 
          :x2="line.x2" 
          :y2="line.y2" 
          :stroke="line.stroke || 'black'"
          :stroke-width="line.strokeWidth || 2" 
          :stroke-dasharray="line.strokeDasharray || '0'"
          style="pointer-events: none"
        />
        <!-- Line Selection Handles -->
        <g v-if="store.selectedIds.includes(line.id)">
           <circle 
             :cx="line.x1" 
             :cy="line.y1" 
             r="6" 
             fill="#42b983" 
             class="line-handle"
             @mousedown.stop.prevent="startLineResize($event, line, 'start')"
           />
           <circle 
             :cx="line.x2" 
             :cy="line.y2" 
             r="6" 
             fill="#42b983" 
             class="line-handle"
             @mousedown.stop.prevent="startLineResize($event, line, 'end')"
           />
        </g>
      </g>

      <!-- Temporary Line Drawing -->
      <g id="temp-layer" v-if="tempLine">
        <line 
          :x1="tempLine.x1" 
          :y1="tempLine.y1" 
          :x2="tempLine.x2" 
          :y2="tempLine.y2" 
          stroke="black" 
          stroke-width="2" 
          stroke-dasharray="5,5" 
        />
      </g>

      <!-- Snap Point Indicator -->
      <circle 
        v-if="snapPoint && (store.mode === 'line' || activeLineHandle)" 
        :cx="snapPoint.x" 
        :cy="snapPoint.y" 
        r="5" 
        fill="red" 
        stroke="white" 
        stroke-width="2" 
        style="pointer-events: none;" 
      />

      <!-- Elements -->
      <g 
        v-for="element in store.elements" 
        :key="element.id"
        class="pid-symbol"
        :class="{ 'is-drawing': store.mode === 'line' }"
        :transform="`translate(${element.x + element.width/2}, ${element.y + element.height/2}) rotate(${element.rotation || 0}) translate(${-element.width/2}, ${-element.height/2})`"
        @mousedown="handleElementMouseDown($event, element)"
        @contextmenu.prevent.stop="handleElementContextMenu($event, element)"
      >
        <!-- Text Element Special Handling -->
        <text 
          v-if="element.type === 'Text'"
          :x="element.width/2"
          :y="element.height/2"
          text-anchor="middle"
          dominant-baseline="middle"
          :font-size="element.fontSize || 16"
          :fill="element.fill || 'black'"
          style="user-select: none; pointer-events: none;"
        >{{ element.text }}</text>

        <!-- Custom SVG Symbol (VSD 1:1) -->
        <g 
          v-else-if="element.custom_svg"
          class="symbol-shape custom-svg" 
          v-html="element.custom_svg"
          style="pointer-events: none; width: 100%; height: 100%;"
        ></g>

        <!-- Standard SVG Symbol -->
        <g 
          v-else
          class="symbol-shape" 
          :transform="getScaleTransform(element)" 
          v-html="getSymbolSvg(element.type)"
          style="pointer-events: none;"
          :style="{ fill: element.fill && element.fill !== 'none' ? element.fill : undefined }"
        ></g>
        
        <!-- Smart Hit Area (Only fires on stroke for unselected large boxes) -->
        <rect 
          :width="element.width" 
          :height="element.height" 
          fill="transparent" 
          :stroke="store.selectedIds.includes(element.id) ? 'transparent' : 'rgba(0,0,0,0.01)'" 
          :stroke-width="10"
          :style="{ pointerEvents: (element.width > 100 && element.height > 100 && !store.selectedIds.includes(element.id)) ? 'stroke' : 'all' }"
        />
        
        <!-- Confidence Highlight Overlay -->
        <rect
          v-if="element.type !== 'Text' && element.score !== undefined && element.score < store.confidenceThreshold"
          :width="element.width"
          :height="element.height"
          fill="rgba(255, 0, 0, 0.3)"
          stroke="red"
          stroke-width="2"
          style="pointer-events: none;"
        />
        
        <!-- Selection Box & Handles (Rendered inside the transform group for rotation support) -->
        <g v-if="store.selectedIds.includes(element.id)">
          <rect 
            :width="element.width" 
            :height="element.height" 
            fill="none" 
            stroke="#2196F3" 
            stroke-width="1" 
            stroke-dasharray="4,4"
            style="pointer-events: none;"
          />
          
          <!-- Only show handles if SINGLE selection to avoid clutter -->
          <g v-if="store.selectedIds.length === 1">
            <!-- Resize Handles -->
            <!-- NW -->
            <rect 
              x="-10" y="-10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle nw"
              @mousedown.stop.prevent="startResize($event, element, 'nw')"
            />
            <!-- N -->
            <rect 
              :x="element.width / 2 - 10" y="-10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle n"
              @mousedown.stop.prevent="startResize($event, element, 'n')"
            />
            <!-- NE -->
            <rect 
              :x="element.width - 10" y="-10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle ne"
              @mousedown.stop.prevent="startResize($event, element, 'ne')"
            />
            <!-- E -->
            <rect 
              :x="element.width - 10" :y="element.height / 2 - 10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle e"
              @mousedown.stop.prevent="startResize($event, element, 'e')"
            />
            <!-- SW -->
            <rect 
              x="-10" :y="element.height - 10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle sw"
              @mousedown.stop.prevent="startResize($event, element, 'sw')"
            />
            <!-- S -->
            <rect 
              :x="element.width / 2 - 10" :y="element.height - 10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle s"
              @mousedown.stop.prevent="startResize($event, element, 's')"
            />
            <!-- SE -->
            <rect 
              :x="element.width - 10" :y="element.height - 10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle se"
              @mousedown.stop.prevent="startResize($event, element, 'se')"
            />
            <!-- W -->
            <rect 
              x="-10" :y="element.height / 2 - 10" width="20" height="20" 
              fill="white" stroke="#2196F3"
              class="resize-handle w"
              @mousedown.stop.prevent="startResize($event, element, 'w')"
            />
            
            <!-- Rotation Handle -->
            <line 
              :x1="element.width / 2" 
              y1="0" 
              :x2="element.width / 2" 
              y2="-40" 
              stroke="#2196F3"
              class="rotate-handle"
              @mousedown.stop.prevent="startRotate($event, element)"
            />
            <circle 
              :cx="element.width / 2" 
              cy="-40" 
              r="10" 
              fill="white" 
              stroke="#2196F3"
              class="rotate-handle"
              @mousedown.stop.prevent="startRotate($event, element)"
            />
          </g>
        </g>
      </g>
      
      <!-- Selection Box -->
      <rect 
        v-if="selectionRect"
        :x="selectionRect.x"
        :y="selectionRect.y"
        :width="selectionRect.width"
        :height="selectionRect.height"
        fill="rgba(33, 150, 243, 0.2)"
        stroke="#2196F3"
        stroke-width="1"
        style="pointer-events: none;"
      />
    </svg>
    
    <div class="canvas-hint" v-if="store.mode === 'line'">
      点击并拖动以绘制连接线
    </div>
  </main>
</template>

<script setup>
import { ref, onMounted, onUnmounted, defineExpose, computed, defineEmits } from 'vue'
import { useCanvasStore } from '../stores/canvasStore'
import { PID_SYMBOLS } from '../utils/symbols'
import jsPDF from 'jspdf'
import html2canvas from 'html2canvas'

const store = useCanvasStore()
const canvasRef = ref(null)
const emit = defineEmits(['open-symbol-selector'])

const tempLine = ref(null)
const isDragging = ref(false)
const dragStart = ref({ x: 0, y: 0 })
const isResizing = ref(false)
const isRotating = ref(false)
const activeHandle = ref(null)
const activeLineHandle = ref(null)
const initialElementState = ref(null)
const hasMoved = ref(false)
const snapPoint = ref(null)

const selectionStart = ref(null)
const selectionRect = ref(null)
const isBoxSelecting = ref(false)
const dragOffsets = ref({}) // { id: {dx, dy} }

// Context Menu State
const showContextMenu = ref(false)
const contextMenuPos = ref({ x: 0, y: 0 })
const contextMenuTargetPos = ref({ x: 0, y: 0 }) // Canvas coordinates for paste
const isExporting = ref(false)
const contextMenuType = ref('background') // 'element', 'line', 'background'
const bgColorInput = ref(null)

const handleBgColorChange = (e) => {
  store.setBackgroundColor(e.target.value)
}

const triggerBgColorPicker = () => {
    bgColorInput.value.click()
    showContextMenu.value = false
}

const handleKeyDown = (e) => {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return

  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
    if (e.shiftKey) {
       store.redo()
    } else {
       store.undo()
    }
    e.preventDefault()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
    store.redo()
    e.preventDefault()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
    store.copy()
    e.preventDefault()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v') {
    store.paste()
    e.preventDefault()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'x') {
    store.cut()
    e.preventDefault()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a') {
    // Select All
    const allIds = [...store.elements.map(e => e.id), ...store.lines.map(l => l.id)]
    store.selectedIds = allIds
    e.preventDefault()
  } else if (e.key === 'Delete' || e.key === 'Backspace') {
    handleDelete()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
})

const getSymbolSvg = (type) => PID_SYMBOLS[type]?.svg || ''

// Scale SVG content to fit element bounds
const getScaleTransform = (element) => {
  const def = PID_SYMBOLS[element.type]
  if (!def) return ''
  const sx = element.width / def.width
  const sy = element.height / def.height
  return `scale(${sx}, ${sy})`
}

let cachedContainerRect = null
let rectCacheTime = 0

const getMousePos = (e) => {
  const container = canvasRef.value
  if (!container) return { x: 0, y: 0 }
  
  const now = performance.now()
  // Force refresh cache on mousedown to ensure accurate coordinates when starting a drag
  if (e && e.type === 'mousedown') {
    cachedContainerRect = null
  }
  
  // Cache container rect for 1000ms to completely eliminate layout thrashing during continuous dragging
  if (!cachedContainerRect || now - rectCacheTime > 1000) {
    cachedContainerRect = container.getBoundingClientRect()
    rectCacheTime = now
  }
  
  const rect = cachedContainerRect
  const scale = store.canvasScale || 1

  return {
    x: (e.clientX - rect.left + container.scrollLeft) / scale,
    y: (e.clientY - rect.top + container.scrollTop) / scale
  }
}

const startNodeElement = computed(() => 
  store.pathQueryStartNode ? store.elements.find(e => e.id === store.pathQueryStartNode) : null
)

const endNodeElement = computed(() => 
  store.pathQueryEndNode ? store.elements.find(e => e.id === store.pathQueryEndNode) : null
)

const getLineById = (id) => store.lines.find(l => l.id === id)

const handleCanvasWheel = (e) => {
  if (e.ctrlKey || e.metaKey) {
    e.preventDefault()
    const delta = e.deltaY > 0 ? -0.1 : 0.1
    let newScale = store.canvasScale + delta
    newScale = Math.max(0.1, Math.min(newScale, 5.0))
    store.setCanvasScale(newScale)
  }
}

// Helper to rotate point around origin
const rotatePoint = (x, y, angle) => {
  const rad = angle * Math.PI / 180
  return {
    x: x * Math.cos(rad) - y * Math.sin(rad),
    y: x * Math.sin(rad) + y * Math.cos(rad)
  }
}

const getSnapPoint = (x, y) => {
  const threshold = 15
  let minDist = threshold
  let closest = null

  // Check elements (midpoints of sides)
  store.elements.forEach(el => {
    // Skip text elements for snapping
    if (el.type === 'Text') return

    const cx = el.x + el.width/2
    const cy = el.y + el.height/2
    const angle = el.rotation || 0
    
    // Unrotated midpoints relative to center
    const localPoints = [
      { x: 0, y: -el.height/2 }, // Top
      { x: 0, y: el.height/2 },  // Bottom
      { x: -el.width/2, y: 0 },  // Left
      { x: el.width/2, y: 0 }    // Right
    ]

    localPoints.forEach(p => {
       const rp = rotatePoint(p.x, p.y, angle)
       const absX = cx + rp.x
       const absY = cy + rp.y
       const dist = Math.hypot(absX - x, absY - y)
       if (dist < minDist) {
         minDist = dist
         closest = { x: absX, y: absY, id: el.id }
       }
    })
  })

  // Check lines (endpoints) - Snap to other lines? Maybe not needed for binding to elements
  // But good for line-to-line snap.
  store.lines.forEach(l => {
     [ {x: l.x1, y: l.y1}, {x: l.x2, y: l.y2} ].forEach(p => {
       const dist = Math.hypot(p.x - x, p.y - y)
       if (dist < minDist) {
         minDist = dist
         closest = { ...p, id: null } // Don't bind to lines for now, or use line ID?
       }
     })
  })

  return closest
}

const handleDrop = (e) => {
  const type = e.dataTransfer.getData('type')
  if (type) {
    const pos = getMousePos(e)
    store.addElement(type, pos.x, pos.y)
  }
}

const handleElementContextMenu = (e, element) => {
  if (!store.selectedIds.includes(element.id)) {
      store.setSelection(element.id)
  }
  handleContextMenu(e, 'element')
}

const connectedLineOffsets = ref({})

const handleLineMouseDown = (e, line) => {
  e.stopPropagation()
  if (store.mode !== 'select') return

  if (e.ctrlKey || e.shiftKey) {
    store.toggleSelection(line.id)
  } else {
    if (!store.selectedIds.includes(line.id)) {
      store.setSelection(line.id)
    }
  }

  isDragging.value = true
  isResizing.value = false
  isRotating.value = false
  hasMoved.value = false
  dragStart.value = getMousePos(e)
  
  // Calculate offsets for all selected elements/lines
  const offsets = {}
  
  // Elements
  store.elements.forEach(el => {
    if (store.selectedIds.includes(el.id)) {
      offsets[el.id] = {
        dx: el.x - dragStart.value.x,
        dy: el.y - dragStart.value.y,
        initial: { ...el }
      }
    }
  })

  // Lines
  store.lines.forEach(l => {
    if (store.selectedIds.includes(l.id)) {
      offsets[l.id] = {
        initial: { ...l }
      }
    }
  })

  dragOffsets.value = offsets
  connectedLineOffsets.value = {} // Reset connected lines
}

const handleElementMouseDown = (e, element) => {
  if (store.mode === 'path-query') {
    e.stopPropagation()
    if (!store.pathQueryStartNode) {
      store.setPathQueryStartNode(element.id)
    } else if (!store.pathQueryEndNode && element.id !== store.pathQueryStartNode) {
      store.setPathQueryEndNode(element.id)
    } else {
      // Reset if clicking again or clicking start node to restart
      store.setPathQueryStartNode(element.id)
    }
    return
  }

  if (store.mode === 'line' || store.mode === 'text') {
    return
  }
  
  e.stopPropagation()

  if (store.mode !== 'select') return
  
  if (e.target.classList && (e.target.classList.contains('resize-handle') || e.target.classList.contains('rotate-handle'))) {
    return
  }

  if (isResizing.value || isRotating.value) {
    return
  }

  // Multi-selection logic
  if (e.ctrlKey || e.shiftKey) {
    store.toggleSelection(element.id)
  } else {
    if (!store.selectedIds.includes(element.id)) {
      store.setSelection(element.id)
    }
  }

  isDragging.value = true
  isResizing.value = false
  isRotating.value = false
  hasMoved.value = false
  dragStart.value = getMousePos(e)
  
  // Calculate offsets for all selected elements relative to mouse
  const offsets = {}
  store.elements.forEach(el => {
    if (store.selectedIds.includes(el.id)) {
      offsets[el.id] = {
        dx: el.x - dragStart.value.x,
        dy: el.y - dragStart.value.y,
        initial: { ...el }
      }
    }
  })
  dragOffsets.value = offsets
  
  // Identify connected lines for binding movement
  const connected = {}
  store.selectedIds.forEach(elId => {
    store.lines.forEach(l => {
       // Only track if line is NOT selected (selected lines move via dragOffsets)
       if (!store.selectedIds.includes(l.id)) {
         let isConnected = false
         if (l.startElementId === elId) {
             if (!connected[l.id]) connected[l.id] = { ...l, moveStart: true }
             else connected[l.id].moveStart = true
             isConnected = true
         }
         if (l.endElementId === elId) {
             if (!connected[l.id]) connected[l.id] = { ...l, moveEnd: true }
             else connected[l.id].moveEnd = true
             isConnected = true
         }
       }
    })
  })
  connectedLineOffsets.value = connected
  
  // Only for single selection we need initialElementState for other things?
  // Actually we can just use dragOffsets for everything moving related.
  initialElementState.value = { ...element }
}

const startResize = (e, element, handle) => {
  e.stopPropagation()
  isResizing.value = true
  isDragging.value = false
  isRotating.value = false
  activeLineHandle.value = null
  hasMoved.value = false
  activeHandle.value = handle
  dragStart.value = getMousePos(e)
  initialElementState.value = { ...element }
}

const startLineResize = (e, line, handle) => {
  e.stopPropagation()
  activeLineHandle.value = { id: line.id, handle }
  isDragging.value = false
  isResizing.value = false
  isRotating.value = false
  hasMoved.value = false
  dragStart.value = getMousePos(e)
}

const startRotate = (e, element) => {
  e.stopPropagation()
  isRotating.value = true
  isDragging.value = false
  isResizing.value = false
  hasMoved.value = false
  
  const cx = element.x + element.width / 2
  const cy = element.y + element.height / 2
  
  const pos = getMousePos(e)
  dragStart.value = pos

  initialElementState.value = { 
    ...element, 
    cx, 
    cy, 
    startAngle: Math.atan2(pos.y - cy, pos.x - cx) 
  }
}

const handleMouseDown = (e) => {
  if (showContextMenu.value) {
    showContextMenu.value = false
    return
  }

  const pos = getMousePos(e)

  if (store.mode === 'line') {
    const target = snapPoint.value || pos
    tempLine.value = { 
      x1: target.x, 
      y1: target.y, 
      x2: target.x, 
      y2: target.y,
      startId: snapPoint.value ? snapPoint.value.id : null
    }
  } else if (store.mode === 'text') {
    store.addElement('Text', pos.x, pos.y)
    store.setMode('select') // Switch back after adding text
  } else if (!isDragging.value && !isResizing.value && !isRotating.value) {
    // Click on empty space (Since all interactive elements stopPropagation, 
    // any event reaching here must be on the background)
    if (!e.ctrlKey && !e.shiftKey) {
      store.setSelection(null)
      store.resetPathQuery()
    }
    // Start Box Selection
    isBoxSelecting.value = true
    selectionStart.value = pos
    selectionRect.value = { x: pos.x, y: pos.y, width: 0, height: 0 }
  }
}

let moveRAF = null
let lastMoveEvent = null

const handleMouseMove = (e) => {
  lastMoveEvent = e
  if (moveRAF) return
  
  moveRAF = requestAnimationFrame(() => {
    moveRAF = null
    if (!lastMoveEvent) return
    
    const currentEvent = lastMoveEvent
    const pos = getMousePos(currentEvent)
    
    if (store.mode === 'line') {
    const snap = getSnapPoint(pos.x, pos.y)
    snapPoint.value = snap
    
    if (tempLine.value) {
        const target = snap || pos
        tempLine.value.x2 = target.x
        tempLine.value.y2 = target.y
    }
  } else if (activeLineHandle.value) {
    // Line Endpoint Dragging
    hasMoved.value = true
    const snap = getSnapPoint(pos.x, pos.y)
    snapPoint.value = snap // Show snap indicator
    const target = snap || pos
    
    const lineId = activeLineHandle.value.id
    const handle = activeLineHandle.value.handle
    
    const updates = {}
    if (handle === 'start') {
        updates.x1 = target.x
        updates.y1 = target.y
        updates.startElementId = snap ? snap.id : null
    } else {
        updates.x2 = target.x
        updates.y2 = target.y
        updates.endElementId = snap ? snap.id : null
    }
    store.updateLine(lineId, updates)
  } else if (isBoxSelecting.value) {
    const start = selectionStart.value
    const width = Math.abs(pos.x - start.x)
    const height = Math.abs(pos.y - start.y)
    const x = Math.min(pos.x, start.x)
    const y = Math.min(pos.y, start.y)
    selectionRect.value = { x, y, width, height }
  } else if (isResizing.value && store.selectedIds.length === 1) {
    // Resizing Logic (Only for single selection)
    hasMoved.value = true
    const init = initialElementState.value
    const angle = init.rotation || 0
    
    // Center of the unrotated box in SVG coords
    const cx = init.x + init.width / 2
    const cy = init.y + init.height / 2
    
    // Map handle to Anchor Position relative to Center (in unrotated local space)
    let anchorRelX = 0
    let anchorRelY = 0
    
    // Determine anchor based on active handle (opposite side)
    if (activeHandle.value.includes('n')) anchorRelY = 0.5  // Anchor is Bottom
    if (activeHandle.value.includes('s')) anchorRelY = -0.5 // Anchor is Top
    if (activeHandle.value.includes('w')) anchorRelX = 0.5  // Anchor is Right
    if (activeHandle.value.includes('e')) anchorRelX = -0.5 // Anchor is Left
    
    // Anchor position in unrotated local space relative to center
    const anchorLocalX = anchorRelX * init.width
    const anchorLocalY = anchorRelY * init.height
    
    // Anchor position in Screen Space
    const anchorRotated = rotatePoint(anchorLocalX, anchorLocalY, angle)
    const anchorScreenX = cx + anchorRotated.x
    const anchorScreenY = cy + anchorRotated.y
    
    // Mouse Position relative to Anchor in Screen Space
    const mouseDiffX = pos.x - anchorScreenX
    const mouseDiffY = pos.y - anchorScreenY
    
    // Rotate Mouse Diff back to Unrotated Local Space
    const mouseLocal = rotatePoint(mouseDiffX, mouseDiffY, -angle)
    
    // Calculate New Dimensions based on Mouse Local Position
    let newW = init.width
    let newH = init.height
    
    if (activeHandle.value.includes('e') || activeHandle.value.includes('w')) {
        if (activeHandle.value.includes('e')) {
             newW = Math.max(10, mouseLocal.x)
        } else {
             newW = Math.max(10, -mouseLocal.x)
        }
    }
    
    if (activeHandle.value.includes('s') || activeHandle.value.includes('n')) {
        if (activeHandle.value.includes('s')) {
             newH = Math.max(10, mouseLocal.y)
        } else {
             newH = Math.max(10, -mouseLocal.y)
        }
    }
    
    // Aspect ratio lock with Shift key (only for corner handles)
    if (currentEvent.shiftKey && activeHandle.value.length === 2) {
      const ratio = init.width / init.height
      if (Math.abs(newW - init.width) > Math.abs(newH - init.height)) {
        newH = newW / ratio
      } else {
        newW = newH * ratio
      }
    }
    
    // Calculate New Center Position
    let centerXOffset = 0
    if (activeHandle.value.includes('w')) centerXOffset = -newW / 2
    if (activeHandle.value.includes('e')) centerXOffset = newW / 2
    
    let centerYOffset = 0
    if (activeHandle.value.includes('n')) centerYOffset = -newH / 2
    if (activeHandle.value.includes('s')) centerYOffset = newH / 2
    
    const centerOffsetRotated = rotatePoint(centerXOffset, centerYOffset, angle)
    const newCx = anchorScreenX + centerOffsetRotated.x
    const newCy = anchorScreenY + centerOffsetRotated.y
    
    // Final X/Y (Top-Left of unrotated box)
    const newX = newCx - newW / 2
    const newY = newCy - newH / 2
    
    // Only update first selected (resizing multiple not supported yet)
    store.updateElement(store.selectedIds[0], { x: newX, y: newY, width: newW, height: newH })
  } else if (isRotating.value && store.selectedIds.length === 1) {
    // Rotating Logic
    hasMoved.value = true
    const init = initialElementState.value
    const currentAngle = Math.atan2(pos.y - init.cy, pos.x - init.cx)
    const deltaAngle = (currentAngle - init.startAngle) * (180 / Math.PI)
    
    store.updateElement(store.selectedIds[0], {
      rotation: (init.rotation || 0) + deltaAngle
    })
  } else if (isDragging.value) {
    // Dragging Logic (Multi)
    hasMoved.value = true
    const dx = pos.x - dragStart.value.x
    const dy = pos.y - dragStart.value.y
    
    // Update selected items (Elements & Lines)
    Object.keys(dragOffsets.value).forEach(id => {
       const offset = dragOffsets.value[id]
       
       // Element
       if (offset.initial.type !== 'line') {
           store.updateElement(id, {
             x: offset.initial.x + dx,
             y: offset.initial.y + dy
           })
       } 
       // Line
       else {
           store.updateLine(id, {
               x1: offset.initial.x1 + dx,
               y1: offset.initial.y1 + dy,
               x2: offset.initial.x2 + dx,
               y2: offset.initial.y2 + dy
           })
       }
    })

    // Update connected lines (Binding)
    Object.keys(connectedLineOffsets.value).forEach(lId => {
        const info = connectedLineOffsets.value[lId]
        const updates = {}
        if (info.moveStart) {
            updates.x1 = info.x1 + dx
            updates.y1 = info.y1 + dy
        }
        if (info.moveEnd) {
            updates.x2 = info.x2 + dx
            updates.y2 = info.y2 + dy
        }
        store.updateLine(lId, updates)
    })
  }
  })
}

const handleMouseUp = () => {
  if (moveRAF) {
    cancelAnimationFrame(moveRAF)
    moveRAF = null
  }
  
  if (store.mode === 'line' && tempLine.value) {
    const target = snapPoint.value || { x: tempLine.value.x2, y: tempLine.value.y2 }
    const startId = tempLine.value.startId
    const endId = snapPoint.value ? snapPoint.value.id : null
    
    store.addLine(tempLine.value.x1, tempLine.value.y1, target.x, target.y, true, {
        startElementId: startId,
        endElementId: endId
    })
    tempLine.value = null
  } else if (isBoxSelecting.value) {
    // Calculate intersection
    const rect = selectionRect.value
    if (rect.width > 0 && rect.height > 0) {
      const selected = []
      // Check elements
      store.elements.forEach(el => {
        // Simple AABB check (ignoring rotation for simplicity in box select)
        if (el.x + el.width > rect.x && el.x < rect.x + rect.width &&
            el.y + el.height > rect.y && el.y < rect.y + rect.height) {
          selected.push(el.id)
        }
      })
      // Check lines
      store.lines.forEach(l => {
        // Check if endpoints are inside
        const p1Inside = l.x1 >= rect.x && l.x1 <= rect.x + rect.width && l.y1 >= rect.y && l.y1 <= rect.y + rect.height
        const p2Inside = l.x2 >= rect.x && l.x2 <= rect.x + rect.width && l.y2 >= rect.y && l.y2 <= rect.y + rect.height
        if (p1Inside || p2Inside) {
          selected.push(l.id)
        }
      })
      
      // Merge with existing if shift/ctrl? Usually box select replaces unless modifier
      // For now, let's say it replaces
      store.selectedIds = selected
    }
    isBoxSelecting.value = false
    selectionRect.value = null
  } else if ((isDragging.value || isResizing.value || isRotating.value || activeLineHandle.value) && hasMoved.value) {
    store.recordSnapshot()
  }
  
  isDragging.value = false
  isResizing.value = false
  isRotating.value = false
  isBoxSelecting.value = false
  activeHandle.value = null
  activeLineHandle.value = null
  initialElementState.value = null
}

const handleDelete = () => {
  store.cut() // Cut deletes selection
}

const handleContextMenu = (e, type = 'background') => {
  e.preventDefault()
  contextMenuType.value = type
  
  const rect = canvasRef.value.getBoundingClientRect()
  const scrollLeft = canvasRef.value.scrollLeft || 0
  const scrollTop = canvasRef.value.scrollTop || 0
  
  contextMenuPos.value = {
    x: (e.clientX - rect.left) + scrollLeft,
    y: (e.clientY - rect.top) + scrollTop
  }
  
  // Save canvas coordinates for potential paste operation
  const pos = getMousePos(e)
  contextMenuTargetPos.value = {
    x: pos.x,
    y: pos.y
  }

  showContextMenu.value = true
}

const handleCanvasContextMenu = (e) => {
    handleContextMenu(e, 'background')
}

const handleLineContextMenu = (e, line) => {
  if (!store.selectedIds.includes(line.id)) {
      store.setSelection(line.id)
  }
  handleContextMenu(e, 'line')
}

const handleMenuAction = (action) => {
  switch (action) {
    case 'copy': store.copy(); break
    case 'cut': store.cut(); break
    case 'paste': store.paste(contextMenuTargetPos.value.x, contextMenuTargetPos.value.y); break
    case 'delete': 
      store.selectedIds.forEach(id => {
        store.removeElement(id, false)
        store.removeLine(id, false)
      })
      store.recordSnapshot()
      store.selectedIds = []
      break
    case 'rotate90':
      store.selectedIds.forEach(id => {
         const el = store.elements.find(e => e.id === id)
         if (el) {
           store.updateElement(id, { rotation: (el.rotation || 0) + 90 })
         }
      })
      store.recordSnapshot()
      break
  }
  showContextMenu.value = false
}

const openSymbolSelector = () => {
  emit('open-symbol-selector')
  showContextMenu.value = false
}

const exportPdf = async () => {
  // Deselect everything for clean export
  store.setSelection(null)
  isExporting.value = true
  
  // Wait for Vue to update DOM (remove selection handles and grid)
  await new Promise(resolve => setTimeout(resolve, 100))
  
  const originalPageIndex = store.currentPageIndex
  const hasMultiplePages = store.pages && store.pages.length > 0
  const pageCount = hasMultiplePages ? store.pages.length : 1
  
  try {
    let pdf = null
    
    let exportWidth = store.canvasWidth
    let exportHeight = store.canvasHeight
    
    // Prompt for dimensions once before the loop
    const input = prompt(`请输入导出尺寸 (宽,高)，默认 ${exportWidth},${exportHeight}`, `${exportWidth},${exportHeight}`)
    if (input) {
       const parts = input.split(/[,，]/)
       if (parts.length === 2) {
           exportWidth = parseInt(parts[0].trim()) || store.canvasWidth
           exportHeight = parseInt(parts[1].trim()) || store.canvasHeight
       }
    }

    for (let i = 0; i < pageCount; i++) {
      if (hasMultiplePages) {
        store.setPage(i)
        // Wait for DOM to update with new page content
        await new Promise(resolve => setTimeout(resolve, 300))
      }

      const svgElement = canvasRef.value?.querySelector('.main-canvas')
      if (!svgElement) continue

      // 1. Serialize SVG to XML string
      const originalWidth = svgElement.getAttribute('width')
      const originalHeight = svgElement.getAttribute('height')
      
      svgElement.setAttribute('width', store.canvasWidth)
      svgElement.setAttribute('height', store.canvasHeight)
      
      const serializer = new XMLSerializer()
      let source = serializer.serializeToString(svgElement)
      
      // Restore original attributes
      svgElement.setAttribute('width', originalWidth)
      svgElement.setAttribute('height', originalHeight)

      // Ensure XML declaration and namespace
      if (!source.match(/^<svg[^>]+xmlns="http\:\/\/www\.w3\.org\/2000\/svg"/)) {
        source = source.replace(/^<svg/, '<svg xmlns="http://www.w3.org/2000/svg"')
      }
      
      // 2. Create a temporary Canvas
      const canvas = document.createElement('canvas')

      // Use a smaller scale for faster export and smaller file size
      // scale = 1 is usually enough for PDFs since it's just a snapshot,
      // and it drastically reduces the memory/file size compared to scale = 2
      const scale = 1
      canvas.width = exportWidth * scale
      canvas.height = exportHeight * scale
      
      const ctx = canvas.getContext('2d')
      ctx.scale(scale, scale)

      // Fill white background explicitly
      ctx.fillStyle = '#ffffff'
      ctx.fillRect(0, 0, exportWidth, exportHeight)

      // 3. Load SVG data into an Image object
      const encodedData = window.btoa(unescape(encodeURIComponent(source)))
      const img = new Image()
      const url = 'data:image/svg+xml;base64,' + encodedData

      await new Promise((resolve, reject) => {
        img.onload = () => {
          const hRatio = exportWidth / store.canvasWidth
          const vRatio = exportHeight / store.canvasHeight
          const ratio = Math.min(hRatio, vRatio)
          
          const centerShift_x = (exportWidth - store.canvasWidth * ratio) / 2
          const centerShift_y = (exportHeight - store.canvasHeight * ratio) / 2
          
          ctx.drawImage(img, 0, 0, store.canvasWidth, store.canvasHeight, 
                         centerShift_x, centerShift_y, store.canvasWidth * ratio, store.canvasHeight * ratio)

          // Add black border
          ctx.strokeStyle = '#000000'
          ctx.lineWidth = 2
          ctx.strokeRect(0, 0, exportWidth, exportHeight)

          resolve()
        }
        img.onerror = (e) => reject(new Error('Failed to load SVG image'))
        img.src = url
      })

      // 4. Add to PDF
      // Get image data as JPEG with lower quality to avoid massive base64 strings
      // PNG can be huge and cause "Invalid string length" in jsPDF
      const imgData = canvas.toDataURL('image/jpeg', 0.6)
      const orientation = exportWidth > exportHeight ? 'landscape' : 'portrait'
      
      if (!pdf) {
        pdf = new jsPDF({
          orientation: orientation,
          unit: 'px',
          format: [exportWidth, exportHeight],
          compress: true // Enable compression
        })
      } else {
        pdf.addPage([exportWidth, exportHeight], orientation)
      }
      
      pdf.addImage(imgData, 'JPEG', 0, 0, exportWidth, exportHeight)
    }

    if (pdf) {
      pdf.save('smartpid-export.pdf')
    }

  } catch (err) {
    console.error('Export PDF failed:', err)
    alert('导出PDF失败，请重试')
  } finally {
    if (hasMultiplePages && store.currentPageIndex !== originalPageIndex) {
      store.setPage(originalPageIndex)
    }
    isExporting.value = false
  }
}

defineExpose({
  exportPdf
})
</script>

<style scoped>
.canvas-container {
  flex: 1;
  background-color: #f5f5f5;
  overflow: auto;
  position: relative;
  outline: none;
  display: flex;
}

.main-canvas {
  background-color: white;
  box-shadow: 0 0 20px rgba(0,0,0,0.1);
  margin: auto;
  flex-shrink: 0;
}

.pid-symbol {
  cursor: move;
}

.line-handle {
  cursor: crosshair;
  transition: r 0.2s;
}
.line-handle:hover {
  r: 8;
}

.resize-handle {
  cursor: pointer;
}

.resize-handle.nw, .resize-handle.se { cursor: nwse-resize; }
.resize-handle.ne, .resize-handle.sw { cursor: nesw-resize; }
.resize-handle.n, .resize-handle.s { cursor: ns-resize; }
.resize-handle.w, .resize-handle.e { cursor: ew-resize; }

.rotate-handle {
  cursor: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='%23000000' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.3'/%3E%3C/svg%3E") 12 12, crosshair;
}

.is-drawing {
  pointer-events: none; /* Let clicks pass through to canvas */
}

.rotate-handle:active {
  cursor: grabbing;
}

.canvas-hint {
  position: absolute;
  top: 10px;
  left: 50%;
  transform: translateX(-50%);
  background-color: rgba(0,0,0,0.7);
  color: white;
  padding: 5px 15px;
  border-radius: 20px;
  pointer-events: none;
}

.context-menu {
  position: absolute;
  background-color: white;
  border: 1px solid #ddd;
  box-shadow: 0 2px 10px rgba(0,0,0,0.2);
  border-radius: 4px;
  padding: 5px 0;
  z-index: 1000;
  min-width: 150px;
}

.menu-item {
  padding: 8px 15px;
  cursor: pointer;
  font-size: 0.9rem;
  color: #333;
}

.menu-item:hover:not(.disabled) {
  background-color: #f5f5f5;
  color: var(--primary-color);
}

.menu-item.disabled {
  color: #ccc;
  cursor: default;
}

.separator {
  height: 1px;
  background-color: #eee;
  margin: 5px 0;
}
</style>
