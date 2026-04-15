<template>
  <div class="toolbar">
    <div class="tools">
      <button @click="$emit('toggle-sidebar')" title="显示/隐藏模型库">
        <i class="fas fa-book"></i> 库
      </button>
      <div class="separator"></div>
      <button @click="handleSave" title="保存图纸 (Save)">
        <i class="fas fa-save"></i> 保存
      </button>
      <button @click="handleLoad" title="打开图纸 (Open)">
        <i class="fas fa-folder-open"></i> 打开
      </button>
      <div class="separator"></div>
      <button @click="$emit('fit-canvas')" title="适应屏幕">
        <i class="fas fa-compress-arrows-alt"></i> 适应
      </button>
      <button @click="triggerUpload" title="导入图片/PDF">
        <i class="fas fa-file-upload"></i> 导入PID图纸
      </button>
      <button @click="handleDetect" :disabled="store.isDetecting" title="智能检测">
        <i class="fas" :class="store.isDetecting ? 'fa-spinner fa-spin' : 'fa-magic'"></i> 
        {{ store.isDetecting ? '转换中...' : '转成可编辑图纸' }}
      </button>
      <button @click="store.undo()" title="撤销 (Ctrl+Z)">
        <i class="fas fa-undo"></i>
      </button>
      <div class="separator"></div>
      <button :class="{ active: store.mode === 'select' }" @click="store.setMode('select')" title="选择 (V)">
        <i class="fas fa-mouse-pointer"></i>
      </button>
      <button :class="{ active: store.mode === 'line' }" @click="store.setMode('line')" title="绘制连接线 (L)">
        <i class="fas fa-bezier-curve"></i>
      </button>
      <button :class="{ active: store.mode === 'text' }" @click="store.setMode('text')" title="插入文本 (T)">
        <i class="fas fa-font"></i>
      </button>
      <button :class="{ active: store.mode === 'path-query' }" @click="store.setMode('path-query')" title="查询路径">
        <i class="fas fa-route"></i>
      </button>
      <button @click="goTo3DGraph" title="3D 知识图谱展示">
        <i class="fas fa-cube"></i>
      </button>
      <div class="separator"></div>

      <!-- Confidence Threshold Slider -->
      <div class="confidence-slider" title="置信度低于此阈值的元器件将被高亮">
        <label><i class="fas fa-filter"></i> 置信度筛选: {{ store.confidenceThreshold.toFixed(2) }}</label>
        <input 
          type="range" 
          min="0" 
          max="1" 
          step="0.01" 
          v-model.number="store.confidenceThreshold"
        >
      </div>
      <div class="separator"></div>
      
      <!-- Pagination Controls -->
      <template v-if="store.pages && store.pages.length > 1">
        <button @click="store.setPage(store.currentPageIndex - 1)" :disabled="store.currentPageIndex === 0" title="上一页">
          <i class="fas fa-chevron-left"></i>
        </button>
        <span class="page-indicator">{{ store.currentPageIndex + 1 }} / {{ store.pages.length }}</span>
        <button @click="store.setPage(store.currentPageIndex + 1)" :disabled="store.currentPageIndex === store.pages.length - 1" title="下一页">
          <i class="fas fa-chevron-right"></i>
        </button>
        <div class="separator"></div>
      </template>

      <button @click="handleExport" title="导出图纸">
        <i class="fas fa-file-export"></i> 导出
      </button>
      <button @click="confirmClear" title="清空画布">
        <i class="fas fa-trash"></i>
      </button>
      <div class="separator"></div>
      <!-- <button @click="store.toggleNightMode()" :title="store.isNightMode ? '日间模式' : '夜间模式'">
        <i class="fas" :class="store.isNightMode ? 'fa-sun' : 'fa-moon'"></i>
      </button> -->
    </div>
    <input type="file" ref="fileInput" accept=".pdf,.png,.jpg,.jpeg,.vsd,.vsdx" style="display: none;" @change="handleFileChange">
    <input type="file" ref="loadInput" accept=".json,.pid" style="display: none;" @change="onLoadFileSelected">
    
    <SaveDialog 
      :visible="showSaveDialog" 
      :default-name="defaultSaveName"
      :mode="dialogMode"
      @close="showSaveDialog = false"
      @save="executeSave"
    />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useCanvasStore } from '../stores/canvasStore'
import axios from 'axios'
import SaveDialog from './SaveDialog.vue'

const router = useRouter()
const store = useCanvasStore()
const emit = defineEmits(['toggle-sidebar', 'fit-canvas', 'export-pdf'])
const fileInput = ref(null)
const loadInput = ref(null)
const showSaveDialog = ref(false)
const dialogMode = ref('save')

const defaultSaveName = computed(() => {
  return `PID_Drawing_${new Date().toISOString().slice(0,10)}`
})

const goTo3DGraph = () => {
  router.push('/graph')
}

const handleSave = () => {
  dialogMode.value = 'save'
  showSaveDialog.value = true
}

const handleExport = () => {
  dialogMode.value = 'export'
  showSaveDialog.value = true
}

const doExportKG = async (filename) => {
  try {
    const nodes = store.elements
      .filter(el => el.type !== 'Text')
      .map(el => ({
        id: el.id,
        category: el.type,
        text: el.text || '',
        x: el.x,
        y: el.y
    }))
    
    const edges = store.lines.map(l => ({
        id: l.id,
        start: l.startElementId,
        end: l.endElementId,
        points: [l.x1, l.y1, l.x2, l.y2]
    }))
    
    const res = await axios.post('/api/export/kg', {
        nodes,
        edges
    }, { responseType: 'blob' })
    
    const blob = new Blob([res.data], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    // Ensure .zip extension
    const zipName = filename.toLowerCase().endsWith('.zip') ? filename : `${filename}.zip`
    a.download = zipName
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    
  } catch (err) {
    console.error(err)
    alert('导出知识图谱失败')
  }
}

const executeSave = async ({ name, format }) => {
  const filename = name.endsWith(`.${format}`) ? name : `${name}.${format}`
  
  if (format === 'pid' || format === 'json') {
    try {
      const data = store.exportData()
      const blob = new Blob([data], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Save failed:', e)
      alert('保存失败: ' + e.message)
    }
  } else if (format === 'dwg') {
    await doExportDwg(filename, 'dwg')
  } else if (format === 'dxf') {
    await doExportDwg(filename, 'dxf')
  } else if (format === 'xlsx') {
    await doExportXlsx(filename)
  } else if (format === 'csv') {
    await doExportKG(name) // Pass name without extension, doExportKG adds .zip
  } else if (format === 'pdf') {
    emit('export-pdf', filename) 
  }
}

const doExportXlsx = async (filename) => {
  try {
    const currentPage = store.pages[store.currentPageIndex]
    if (!currentPage || !currentPage.is_vsd) {
      alert('当前文件不是VSD图纸')
      return
    }

    const res = await axios.post('/api/export/vsd_to_xlsx', {
        filename: currentPage.filename
    })

    if (res.data.success && res.data.download_url) {
        let url = res.data.download_url
        if (!url.startsWith('http') && !url.startsWith('data:')) {
             if (!url.startsWith('/')) {
                url = '/' + url
             }
        }
        
        if (filename) {
            try {
                const fileRes = await axios.get(url, { responseType: 'blob' })
                const blobUrl = URL.createObjectURL(fileRes.data)
                const a = document.createElement('a')
                a.href = blobUrl
                a.download = filename
                document.body.appendChild(a)
                a.click()
                document.body.removeChild(a)
                URL.revokeObjectURL(blobUrl)
                return
            } catch (e) {
                console.warn('Failed to download blob for renaming, falling back to direct open', e)
            }
        }
        window.open(url, '_blank')
    } else {
        alert('导出失败: ' + (res.data.message || '未知错误'))
    }
  } catch (err) {
    console.error(err)
    alert('导出请求失败')
  }
}

const handleLoad = () => {
  loadInput.value.click()
}

const onLoadFileSelected = (e) => {
  const file = e.target.files[0]
  if (!file) return
  
  const reader = new FileReader()
  reader.onload = (e) => {
    const success = store.importData(e.target.result)
    if (success) {
      alert('图纸加载成功！')
    } else {
      alert('图纸加载失败，文件格式可能不正确。')
    }
    // Clear input so same file can be selected again
    loadInput.value.value = ''
  }
  reader.readAsText(file)
}

const triggerUpload = () => {
  fileInput.value.click()
}

const handleFileChange = async (e) => {
  const file = e.target.files[0]
  if (!file) return
  
  const formData = new FormData()
  formData.append('file', file)
  
  try {
    const res = await axios.post('/api/upload', formData)
    if (res.data.success) {
      if (res.data.pages && res.data.pages.length > 0) {
        store.setPages(res.data.pages)
      } else {
        store.setPages([{
           image_id: res.data.image_id,
           image_url: res.data.image_url,
           width: res.data.width,
           height: res.data.height
        }])
      }
      
      // Let the store handle the initial page load which sets referenceImage etc.
      // But we still need to wait for image to load if dimensions are missing
      const currentPage = store.pages[0] || res.data
      if (!currentPage.width || !currentPage.height) {
        const img = new Image()
        img.onload = () => {
          store.setReferenceImage(currentPage.image_url, img.width, img.height)
        }
        let src = currentPage.image_url
        if (src && !src.startsWith('http') && !src.startsWith('data:')) {
           if (!src.startsWith('/')) src = '/' + src
        }
        img.src = src
      }

      alert('图纸导入成功')
      console.log(res.data);
      
    } else {
      alert('上传失败: ' + res.data.message)
    }
  } catch (err) {
    console.error(err)
    alert('上传请求失败')
  }
}

const handleDetect = async () => {
  if (!store.imageId) {
    alert('请先导入图片')
    return
  }
  
  store.isDetecting = true
  const originalPageIndex = store.currentPageIndex
  try {
    if (store.pages && store.pages.length > 1) {
      for (let i = 0; i < store.pages.length; i++) {
        store.setPage(i)
        
        const res = await axios.post(`/api/detect/${store.pages[i].image_id}`)
        const data = res.data
        
        if (data.success !== false) {
            // Prefer the data returned directly in 'result' from the /api/detect endpoint
            // to avoid fetching from global state which might be overwritten in concurrent/batch scenarios
            let boxes = data.result?.detection_boxes || data.boxes
            let lines = data.result?.lines || data.lines
            let texts = data.result?.texts || data.texts
            
            if (!boxes) {
                const boxRes = await axios.get('/api/boxes')
                boxes = boxRes.data.boxes
                lines = boxRes.data.lines
                texts = boxRes.data.texts
            }
            
            store.loadDetectionResults(boxes, lines, texts)
            if (data.result && data.result.page_width && data.result.page_height) {
                store.setCanvasSize(data.result.page_width, data.result.page_height)
            }
            
            // Save the state explicitly for this page after loading results
            store.pages[i].elements = JSON.parse(JSON.stringify(store.elements))
            store.pages[i].lines = JSON.parse(JSON.stringify(store.lines))
            if (data.result && data.result.page_width && data.result.page_height) {
                store.pages[i].width = data.result.page_width
                store.pages[i].height = data.result.page_height
            }
        } else {
            console.error(`第 ${i + 1} 页检测失败: ${data.message}`)
        }
      }
      
      store.setPage(originalPageIndex)
      alert('所有页面解析完成')
    } else {
      const res = await axios.post(`/api/detect/${store.imageId}`)
      const data = res.data
      
      if (data.success !== false) {
          let boxes = data.result?.detection_boxes || data.boxes
          let lines = data.result?.lines || data.lines
          let texts = data.result?.texts || data.texts
          
          if (!boxes) {
              const boxRes = await axios.get('/api/boxes')
              boxes = boxRes.data.boxes
              lines = boxRes.data.lines
              texts = boxRes.data.texts
          }
          
          store.loadDetectionResults(boxes, lines, texts)
          if (data.result && data.result.page_width && data.result.page_height) {
              store.setCanvasSize(data.result.page_width, data.result.page_height)
              if (store.pages && store.pages.length > 0) {
                  store.pages[0].width = data.result.page_width
                  store.pages[0].height = data.result.page_height
              }
          }
      } else {
          alert('检测失败: ' + data.message)
      }
    }
  } catch (err) {
    console.error(err)
    alert('检测请求失败')
  } finally {
    store.isDetecting = false
  }
}

const confirmClear = () => {
  if (confirm('确定清空画布吗？')) {
    store.clearCanvas()
  }
}

const doExportDwg = async (filename, targetFormat = 'dwg') => {
  try {
    const items = store.elements.filter(el => el.type !== 'Text').map(el => ({
        bbox: [el.x, el.y, el.x + el.width, el.y + el.height],
        category: el.type,
        ocr_text: el.text || '',
        rotation: el.rotation || 0
    }))
    
    const texts = store.elements.filter(el => el.type === 'Text').map(el => ({
        text: el.text || '',
        x: el.x,
        y: el.y,
        width: el.width,
        height: el.height,
        rotation: el.rotation || 0
    }))
    
    const lines = store.lines.map(l => ({
        points: [l.x1, l.y1, l.x2, l.y2]
    }))
    
    const res = await axios.post('/api/export/dxf', {
        items,
        lines,
        texts,
        target_format: targetFormat // Explicitly request DWG or DXF
    })
    
    if (res.data.success && res.data.download_url) {
        if (res.data.message) {
            alert(res.data.message)
        }
        let url = res.data.download_url
        // Ensure absolute path if relative
        if (!url.startsWith('http') && !url.startsWith('data:')) {
             if (!url.startsWith('/')) {
                url = '/' + url
             }
        }
        
        // If filename is provided, try to download as blob to rename
        if (filename) {
            try {
                if (url.endsWith('.dxf') && filename.toLowerCase().endsWith('.dwg')) {
                    filename = filename.replace(/\.dwg$/i, '.dxf')
                }
                const fileRes = await axios.get(url, { responseType: 'blob' })
                const blobUrl = URL.createObjectURL(fileRes.data)
                const a = document.createElement('a')
                a.href = blobUrl
                a.download = filename
                document.body.appendChild(a)
                a.click()
                document.body.removeChild(a)
                URL.revokeObjectURL(blobUrl)
                return
            } catch (e) {
                console.warn('Failed to download blob for renaming, falling back to direct open', e)
            }
        }
        
        window.open(url, '_blank')
    } else {
        alert('导出失败: ' + (res.data.message || '未知错误'))
    }
  } catch (err) {
    console.error(err)
    alert('导出请求失败')
  }
}
</script>

<style scoped>
.toolbar {
  height: var(--header-height);
  background-color: white;
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  padding: 0 20px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
  z-index: 10;
}

.logo {
  font-weight: bold;
  font-size: 1.2rem;
  margin-right: 40px;
  color: var(--primary-color);
}

.tools {
  display: flex;
  gap: 10px;
  align-items: center;
}

button {
  background: none;
  border: 1px solid transparent;
  padding: 8px 12px;
  border-radius: 4px;
  cursor: pointer;
  color: #555;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 6px;
}

button:hover {
  background-color: #f0f7ff;
  color: var(--primary-color);
}

button.active {
  background-color: #e3f2fd;
  color: var(--primary-color);
  border-color: #bbdefb;
}

.separator {
  width: 1px;
  height: 24px;
  background-color: var(--border-color);
  margin: 0 5px;
}

.confidence-slider {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 0 10px;
  font-size: 12px;
  color: #555;
}

.confidence-slider label {
  margin-bottom: 4px;
}

.confidence-slider input[type="range"] {
  width: 80px;
}

.page-indicator {
  font-size: 14px;
  color: #666;
  margin: 0 5px;
  min-width: 40px;
  text-align: center;
}
</style>