<template>
  <aside class="properties-panel">
    <h3>属性</h3>
    <div class="prop-content">
      <div v-if="selectedItem">
        <!-- LINE PROPERTIES -->
        <div v-if="selectedItem.type === 'line'">
           <div class="prop-header">
             <i class="fas fa-bezier-curve"></i> 连接线属性
           </div>
           
           <div class="form-group">
            <label>颜色:</label>
            <input type="color" :value="selectedItem.stroke || '#000000'" @input="updateLineStroke">
          </div>
          
          <div class="form-group">
            <label>起点 X:</label>
            <input type="number" :value="Math.round(selectedItem.x1)" @change="updateLineX1">
          </div>
          <div class="form-group">
            <label>起点 Y:</label>
            <input type="number" :value="Math.round(selectedItem.y1)" @change="updateLineY1">
          </div>
          <div class="form-group">
            <label>终点 X:</label>
            <input type="number" :value="Math.round(selectedItem.x2)" @change="updateLineX2">
          </div>
          <div class="form-group">
            <label>终点 Y:</label>
            <input type="number" :value="Math.round(selectedItem.y2)" @change="updateLineY2">
          </div>
          
          <div class="form-group">
            <label>粗细:</label>
            <input type="range" min="1" max="10" :value="selectedItem.strokeWidth || 2" @input="updateLineStrokeWidth">
            <span>{{ selectedItem.strokeWidth || 2 }}px</span>
          </div>
           
           <div class="form-group">
             <label>样式:</label>
             <select :value="selectedItem.strokeDasharray === '5,5' ? 'dashed' : (selectedItem.strokeDasharray === '2,2' ? 'dotted' : 'solid')" @change="updateLineStyle">
               <option value="solid">实线</option>
               <option value="dashed">虚线</option>
               <option value="dotted">点线</option>
             </select>
           </div>
           
           <div class="actions">
             <button class="btn-delete" @click="deleteItem">删除</button>
           </div>
        </div>
        
        <!-- ELEMENT PROPERTIES -->
        <div v-else>
           <div class="prop-header">
             <i class="fas fa-cube"></i> {{ getSymbolName(selectedItem.type) }}
           </div>
           
           <div class="form-group">
             <label>名称:</label>
             <input type="text" :value="selectedItem.name || ''" @change="updateName">
           </div>

           <div class="form-group" v-if="selectedItem.type === 'Text'">
            <label>文本:</label>
            <input type="text" :value="selectedItem.text" @input="updateText">
          </div>
           <div class="form-group" v-if="selectedItem.type === 'Text'">
             <label>字号:</label>
             <input type="number" :value="selectedItem.fontSize" @change="updateFontSize">
           </div>

           <div class="form-group" v-if="selectedItem.type !== 'Text' && selectedItem.score !== undefined">
             <label>置信度:</label>
             <input type="text" :value="selectedItem.score.toFixed(4)" readonly disabled class="readonly-input">
           </div>
           
           <div class="form-group">
             <label>X 坐标:</label>
             <input type="number" :value="Math.round(selectedItem.x)" @change="updateX">
           </div>
           <div class="form-group">
             <label>Y 坐标:</label>
             <input type="number" :value="Math.round(selectedItem.y)" @change="updateY">
           </div>
           <div class="form-group">
             <label>宽度:</label>
             <input type="number" :value="Math.round(selectedItem.width)" @change="updateW">
           </div>
           <div class="form-group">
             <label>高度:</label>
             <input type="number" :value="Math.round(selectedItem.height)" @change="updateH">
           </div>
           <div class="form-group">
             <label>旋转:</label>
             <input type="number" :value="Math.round(selectedItem.rotation || 0)" @change="updateRotation">
           </div>
           
           <!-- Fill only for Text or if user wants it (Removed for symbols as requested) -->
           <div class="form-group" v-if="selectedItem.type === 'Text'">
             <label>颜色:</label>
             <input type="color" :value="selectedItem.fill === 'none' ? '#ffffff' : selectedItem.fill" @change="updateFill">
           </div>
           
           <div class="actions">
             <button class="btn-change" @click="$emit('open-symbol-selector')">
               <i class="fas fa-sync-alt"></i> 更改图形
             </button>
             <button class="btn-delete" @click="deleteItem">删除</button>
           </div>
        </div>
      </div>
      <div v-else-if="store.selectedIds.length > 1" class="hint">
        已选择 {{ store.selectedIds.length }} 个元素
        <div class="actions">
           <button class="btn-change" @click="$emit('open-symbol-selector')">
             <i class="fas fa-sync-alt"></i> 批量更改图形
           </button>
           <button class="btn-delete" @click="deleteItem">删除全部</button>
        </div>
      </div>
      
      <!-- PATH QUERY RESULTS -->
      <div v-else-if="store.mode === 'path-query'" class="path-results">
        <div class="prop-header">
          <i class="fas fa-route"></i> 路径查询
        </div>
        
        <div v-if="!store.pathQueryStartNode" class="hint">
          请点击第一个组件作为起点
        </div>
        <div v-else-if="!store.pathQueryEndNode" class="hint">
          <p>起点: <strong>{{ getElementName(store.pathQueryStartNode) }}</strong></p>
          <p>请点击第二个组件作为终点</p>
        </div>
        <div v-else>
           <p>起点: <strong>{{ getElementName(store.pathQueryStartNode) }}</strong></p>
           <p>终点: <strong>{{ getElementName(store.pathQueryEndNode) }}</strong></p>
           
           <div v-if="store.foundPaths.length === 0" class="hint warning">
             未找到连接路径
           </div>
           <div v-else class="path-list">
             <div 
               v-for="(path, index) in store.foundPaths" 
               :key="index" 
               class="path-item"
               :class="{ active: store.activePathIndex === index }"
               @click="store.setActivePathIndex(index)"
             >
               <h4>路径 {{ index + 1 }}</h4>
               <div class="path-steps">
                 <div v-for="(step, sIdx) in getPathSteps(path)" :key="sIdx" class="step-wrapper">
                    <template v-if="step.type === 'node'">
                      <span class="step-node" :title="step.id">{{ getElementName(step.id) }}</span>
                    </template>
                    <template v-else>
                      <span class="step-arrow" :title="'经过 ' + step.ids.length + ' 条线段'"><i class="fas fa-long-arrow-alt-down"></i></span>
                    </template>
                 </div>
               </div>
             </div>
           </div>
           
           <button class="btn-reset" @click="store.resetPathQuery">重新查询</button>
        </div>
      </div>

      <div v-else class="hint">
        请选择元素以查看属性
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { useCanvasStore } from '../stores/canvasStore'
import { PID_SYMBOLS } from '../utils/symbols'

const store = useCanvasStore()
const emit = defineEmits(['open-symbol-selector'])

const selectedItem = computed(() => {
  if (store.selectedIds.length !== 1) return null
  const id = store.selectedIds[0]
  const el = store.elements.find(e => e.id === id)
  if (el) return el
  const line = store.lines.find(l => l.id === id)
  if (line) return line
  return null
})

const getSymbolName = (type) => {
  if (type === 'Text') return '文本'
  return PID_SYMBOLS[type]?.name || type
}

const isElement = (id) => {
  return store.elements.some(e => e.id === id)
}

const getPathSteps = (path) => {
  const steps = []
  let currentConnection = []
  
  path.forEach(id => {
    if (isElement(id)) {
        if (currentConnection.length > 0) {
            steps.push({ type: 'connection', ids: [...currentConnection] })
            currentConnection = []
        }
        steps.push({ type: 'node', id })
    } else {
        currentConnection.push(id)
    }
  })
  
  if (currentConnection.length > 0) {
     steps.push({ type: 'connection', ids: [...currentConnection] })
  }
  return steps
}

const getElementName = (id) => {
  const el = store.elements.find(e => e.id === id)
  if (!el) return '未知组件'
  return getSymbolName(el.type)
}

const updateX = (e) => store.updateElement(store.selectedIds[0], { x: Number(e.target.value) })
const updateY = (e) => store.updateElement(store.selectedIds[0], { y: Number(e.target.value) })
const updateW = (e) => store.updateElement(store.selectedIds[0], { width: Number(e.target.value) })
const updateH = (e) => store.updateElement(store.selectedIds[0], { height: Number(e.target.value) })
const updateName = (e) => store.updateElement(store.selectedIds[0], { name: e.target.value })
const updateRotation = (e) => store.updateElement(store.selectedIds[0], { rotation: Number(e.target.value) })
const updateText = (e) => store.updateElement(store.selectedIds[0], { text: e.target.value.trim() })
const updateFontSize = (e) => store.updateElement(store.selectedIds[0], { fontSize: Number(e.target.value) })
const updateFill = (e) => store.updateElement(store.selectedIds[0], { fill: e.target.value })

const updateLineX1 = (e) => store.updateLine(store.selectedIds[0], { x1: Number(e.target.value) })
const updateLineY1 = (e) => store.updateLine(store.selectedIds[0], { y1: Number(e.target.value) })
const updateLineX2 = (e) => store.updateLine(store.selectedIds[0], { x2: Number(e.target.value) })
const updateLineY2 = (e) => store.updateLine(store.selectedIds[0], { y2: Number(e.target.value) })

const updateLineStroke = (e) => store.updateLine(store.selectedIds[0], { stroke: e.target.value })
const updateLineStrokeWidth = (e) => store.updateLine(store.selectedIds[0], { strokeWidth: Number(e.target.value) })
const updateLineStyle = (e) => {
    const val = e.target.value
    let dash = '0'
    if (val === 'dashed') dash = '5,5'
    if (val === 'dotted') dash = '2,2'
    store.updateLine(store.selectedIds[0], { strokeDasharray: dash })
}

const deleteItem = () => {
  store.cut() // Uses selection
}
</script>

<style scoped>
.properties-panel {
  width: 280px;
  background-color: #ffffff;
  border-left: 1px solid #e0e0e0;
  font-size: 14px;
  display: flex;
  flex-direction: column;
  box-shadow: -2px 0 5px rgba(0,0,0,0.03);
}

h3 {
  padding: 15px 20px;
  border-bottom: 1px solid #e0e0e0;
  font-size: 16px;
  color: #333;
  background-color: #f8f9fa;
  font-weight: 600;
  margin: 0;
}

.prop-content {
  padding: 20px;
  overflow-y: auto;
  flex: 1;
}

.prop-header {
  font-size: 15px;
  font-weight: 600;
  color: #ff4500;
  margin-bottom: 20px;
  padding-bottom: 10px;
  border-bottom: 1px dashed #eee;
  display: flex;
  align-items: center;
  gap: 8px;
}

.hint {
  color: #999;
  font-style: italic;
  font-size: 13px;
  text-align: center;
  margin-top: 50px;
}

.form-group {
  margin-bottom: 15px;
  display: flex;
  align-items: center;
}

.form-group label {
  width: 70px;
  font-size: 13px;
  color: #555;
  font-weight: 500;
}

.form-group input, .form-group select {
  flex: 1;
  padding: 8px 10px;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 13px;
  transition: all 0.2s;
}

.form-group input[type="color"] {
  padding: 2px 4px;
  height: 36px;
  cursor: pointer;
}

.form-group input[type="range"] {
  padding: 0;
  margin-right: 10px;
}

.form-group input:focus, .form-group select:focus {
  border-color: var(--primary-color);
  outline: none;
  box-shadow: 0 0 0 2px rgba(66, 185, 131, 0.1);
}

.readonly-input {
  background-color: #f5f5f5;
  color: #888;
  cursor: not-allowed;
}

.actions {
  margin-top: 30px;
  border-top: 1px solid #eee;
  padding-top: 20px;
}

.btn-delete {
  width: 100%;
  background-color: #fff;
  color: #ff0000;
  border: 1px solid #ff0000;
  padding: 10px;
  border-radius: 6px;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s;
}

.btn-change {
  width: 100%;
  background-color: #fff;
  color: #ff4500;
  border: 1px solid #ff4500;
  padding: 10px;
  border-radius: 6px;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s;
  margin-bottom: 10px;
}

.btn-change:hover {
  background-color: #ff4500;
  color: white;
}

.btn-delete:hover {
  background-color: #ff0000;
  color: white;
}

.path-results {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.path-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
  max-height: 400px;
  overflow-y: auto;
}

.path-item {
  background: #f8f9fa;
  border: 1px solid #e9ecef;
  border-radius: 6px;
  padding: 10px;
  cursor: pointer;
  transition: all 0.2s;
}

.path-item.active {
  background: #e3f2fd;
  border-color: #2196F3;
  box-shadow: 0 0 0 2px rgba(33, 150, 243, 0.2);
}

.path-item:hover {
  background: #e9ecef;
}

.path-item h4 {
  margin: 0 0 10px 0;
  font-size: 13px;
  color: #666;
  border-bottom: 1px solid #eee;
  padding-bottom: 5px;
}

.path-steps {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.step-wrapper {
  display: flex;
  justify-content: center;
  align-items: center;
}

.step-node {
  background: white;
  border: 1px solid #ddd;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  width: 100%;
  text-align: center;
}

.step-arrow {
  color: #aaa;
  font-size: 12px;
}

.btn-reset {
  width: 100%;
  padding: 8px;
  background-color: #6c757d;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  margin-top: 10px;
}

.btn-reset:hover {
  background-color: #5a6268;
}

.warning {
  color: #856404;
  background-color: #fff3cd;
  border: 1px solid #ffeeba;
  padding: 10px;
  border-radius: 4px;
}
</style>