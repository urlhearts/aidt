<template>
  <div class="app-container" :class="{ 'night-mode': store.isNightMode }">
    <div class="app-header">
      <div class="header-content">
        <img src="/LOGO.png" alt="PID Logo" class="app-logo" />
        <h1></h1>
      </div>
    </div>
    <Toolbar @export-pdf="handleExportPdf" @toggle-sidebar="toggleSidebar" @fit-canvas="handleFitCanvas" />
    <div class="main-content">
      <Sidebar v-show="isSidebarVisible" />
      
      <!-- Split View Container -->
      <div class="split-container" ref="splitContainer">
        <!-- Reference Image Panel -->
        <div 
          v-if="store.referenceImage" 
          class="reference-panel" 
          :style="{ width: splitRatio + '%' }"
          @wheel="handleReferenceWheel"
        >
           <div class="reference-content">
             <img 
               :src="getFullImageUrl(store.referenceImage)" 
               alt="Reference" 
               :style="{ width: (store.referenceImageWidth * store.referenceScale) + 'px' }"
             />
           </div>
        </div>

        <!-- Draggable Divider -->
        <div 
          v-if="store.referenceImage" 
          class="resizer" 
          @mousedown="startResize"
        ></div>

        <!-- Canvas Panel -->
        <div class="canvas-panel" ref="canvasPanelRef" :style="{ width: store.referenceImage ? (100 - splitRatio) + '%' : '100%' }">
          <Canvas ref="canvasRef" @open-symbol-selector="handleOpenSymbolSelector" />
        </div>
      </div>

      <PropertiesPanel @open-symbol-selector="handleOpenSymbolSelector" />
    </div>
    
    <SymbolSelector 
      v-if="showSymbolSelector" 
      @close="showSymbolSelector = false" 
      @select="handleSymbolSelected" 
    />
    
    <AIAgent />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useCanvasStore } from '../stores/canvasStore'
import Toolbar from '../components/Toolbar.vue'
import Sidebar from '../components/Sidebar.vue'
import Canvas from '../components/Canvas.vue'
import PropertiesPanel from '../components/PropertiesPanel.vue'
import SymbolSelector from '../components/SymbolSelector.vue'
import AIAgent from '../components/AIAgent.vue'

const store = useCanvasStore()
const canvasRef = ref(null)
const canvasPanelRef = ref(null)
const splitContainer = ref(null)
const splitRatio = ref(50) // Percentage width of the left panel
const isResizing = ref(false)
const isSidebarVisible = ref(true)
const showSymbolSelector = ref(false)

const handleOpenSymbolSelector = () => {
  showSymbolSelector.value = true
}

const handleSymbolSelected = (key) => {
  store.selectedIds.forEach(id => {
    store.changeSymbol(id, key)
  })
  showSymbolSelector.value = false
}

const handleReferenceWheel = (e) => {
  if (e.ctrlKey || e.metaKey) {
    e.preventDefault()
    const delta = e.deltaY > 0 ? -0.1 : 0.1
    let newScale = store.referenceScale + delta
    newScale = Math.max(0.1, Math.min(newScale, 5.0))
    store.setReferenceScale(newScale)
  }
}

const toggleSidebar = () => {
  isSidebarVisible.value = !isSidebarVisible.value
}

const handleFitCanvas = () => {
  const canvasPanel = canvasPanelRef.value
  if (!canvasPanel) return
  
  // Get container dimensions
  const panelWidth = canvasPanel.clientWidth
  const panelHeight = canvasPanel.clientHeight
  
  // Get content dimensions from store
  const contentWidth = store.canvasWidth
  const contentHeight = store.canvasHeight
  
  if (!contentWidth || !contentHeight) return

  // Calculate scale
  // Add some padding, e.g., 40px total (20px each side)
  const padding = 40
  const availableWidth = Math.max(0, panelWidth - padding)
  const availableHeight = Math.max(0, panelHeight - padding)
  
  const scaleX = availableWidth / contentWidth
  const scaleY = availableHeight / contentHeight
  
  // Use the smaller scale to fit both dimensions
  let newScale = Math.min(scaleX, scaleY)
  
  // Clamp scale to reasonable limits
  newScale = Math.max(0.1, Math.min(newScale, 5.0))
  
  store.setCanvasScale(newScale)
}

const handleExportPdf = () => {
  canvasRef.value?.exportPdf()
}

const getFullImageUrl = (url) => {
  if (!url) return ''
  if (url.startsWith('http') || url.startsWith('data:')) return url
  // Assuming backend is on port 8002 as seen in vite.config.js, but better to use relative path if proxied
  // The backend returns /static/uploads/...
  // If we are in dev mode, we might need to prepend backend URL?
  // Actually, Vite proxy should handle /static if configured?
  // Let's check vite.config.js. User showed target: 'http://localhost:8002'.
  // But usually /static is not proxied by default unless configured.
  // Let's assume we need to prepend the backend base URL if it's not a full URL.
  // Or maybe just try to use the proxy.
  
  // If the URL from backend is /static/uploads/..., and we access it from frontend (localhost:5173),
  // we need a proxy rule for /static or use full URL.
  // Let's try prepending the backend URL directly to be safe if proxy is missing for static.
  // Or check if vite config has proxy for /static.
  
  // Safe bet:
  return `http://localhost:8003${url}`
}

const startResize = (e) => {
  isResizing.value = true
  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
}

const handleResize = (e) => {
  if (!isResizing.value || !splitContainer.value) return
  
  const containerRect = splitContainer.value.getBoundingClientRect()
  const newRatio = ((e.clientX - containerRect.left) / containerRect.width) * 100
  
  // Limit ratio between 10% and 90%
  if (newRatio > 10 && newRatio < 90) {
    splitRatio.value = newRatio
  }
}

const stopResize = () => {
  isResizing.value = false
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
}
</script>

<style>
/* Global Night Mode Styles */
.night-mode {
  background-color: #121212;
  color: #e0e0e0;
  --primary-color: #ff4500; /* Update primary color for night mode */
}

.night-mode .app-header {
  background-color: #1e1e1e;
  color: #e0e0e0;
  border-bottom: 1px solid #333;
}

.night-mode .app-header h1 {
  color: #e0e0e0;
}

.night-mode .reference-panel {
  background-color: #1e1e1e !important;
  border-right: 1px solid #333 !important;
}

.night-mode .resizer {
  background-color: #333 !important;
}

/* Component Overrides for Night Mode */
.night-mode .toolbar {
  background-color: #1e1e1e !important;
  border-bottom: 1px solid #333 !important;
  color: #e0e0e0 !important;
}

.night-mode .sidebar {
  background-color: #1e1e1e !important;
  border-right: 1px solid #333 !important;
  color: #e0e0e0 !important;
}

.night-mode .properties-panel {
  background-color: #1e1e1e !important;
  border-left: 1px solid #333 !important;
  color: #e0e0e0 !important;
}

.night-mode .symbol-card {
  background-color: #2d2d2d !important;
  border: 1px solid #333 !important;
  color: #e0e0e0 !important;
}

.night-mode .symbol-card:hover {
  background-color: #3d3d3d !important;
  border-color: #ff4500 !important;
}

.night-mode .form-group label {
  color: #bbb !important;
}

.night-mode input, 
.night-mode select, 
.night-mode textarea {
  background-color: #2d2d2d !important;
  color: #e0e0e0 !important;
  border: 1px solid #444 !important;
}

.night-mode input:focus, 
.night-mode select:focus, 
.night-mode textarea:focus {
  border-color: #ff4500 !important;
}

.night-mode .path-results {
  background-color: #1e1e1e !important;
  border-color: #333 !important;
}

.night-mode .path-item {
  background-color: #2d2d2d !important;
  border-color: #444 !important;
}

/* Night Mode Toolbar Button Overrides */
.night-mode button.active {
  background-color: rgba(255, 69, 0, 0.2) !important;
  color: #ff4500 !important;
  border-color: #ff4500 !important;
}

.night-mode button:hover {
  background-color: rgba(255, 69, 0, 0.1) !important;
  color: #ff4500 !important;
}
</style>

<style scoped>
.app-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.header-content {
  display: flex;
  align-items: center;
}

.app-logo {
  height: 64px;
  width: auto;
  margin-left: 20px;
}

.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.split-container {
  display: flex;
  flex: 1;
  overflow: hidden;
  position: relative;
}

.reference-panel {
  overflow: auto;
  background-color: #f0f0f0;
  border-right: 1px solid #ddd;
  display: flex;
  align-items: center;
  justify-content: center;
}

.reference-content {
  padding: 20px;
}

.reference-content img {
  max-width: 100%;
  box-shadow: 0 0 10px rgba(0,0,0,0.1);
}

.resizer {
  width: 5px;
  background-color: #ccc;
  cursor: col-resize;
  z-index: 10;
  transition: background-color 0.2s;
}

.resizer:hover, .resizer:active {
  background-color: var(--primary-color, #2196F3);
}

.canvas-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
</style>