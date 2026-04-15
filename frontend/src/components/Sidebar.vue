<template>
  <aside class="sidebar" @click="closeContextMenu">
    <h3>模型库</h3>
    <div class="category-list">
      
      <div v-for="(group, index) in groups" :key="index" class="category-group">
        <div class="category-header" @click="toggleGroup(index)">
          <span>{{ group.title }}</span>
          <i class="fas" :class="openGroups[index] ? 'fa-chevron-down' : 'fa-chevron-right'"></i>
        </div>
        
        <div class="category-items" v-show="openGroups[index]">
          <div 
            v-for="key in group.items" 
            :key="key" 
            class="model-item"
            :class="{ 'is-default': store.categoryDefaults[group.title] === key }"
            draggable="true"
            @dragstart="handleDragStart($event, key)"
            @contextmenu.prevent="handleContextMenu($event, group.title, key)"
            :title="getSymbolName(key)"
          >
            <div class="model-preview">
              <svg :viewBox="`0 0 ${symbols[key].width} ${symbols[key].height}`" width="40" height="40" v-html="symbols[key].svg"></svg>
            </div>
            <div class="model-name">{{ symbols[key].name }}</div>
            <div v-if="store.categoryDefaults[group.title] === key" class="default-check" title="默认">
              <i class="fas fa-check-circle"></i>
            </div>
            <div v-if="store.categoryDefaults[`${group.title}_Horizontal`] === key" class="default-check-h" title="水平替换默认">
              <i class="fas fa-arrows-alt-h"></i>
            </div>
            <div v-if="store.categoryDefaults[`${group.title}_Vertical`] === key" class="default-check-v" title="垂直替换默认">
              <i class="fas fa-arrows-alt-v"></i>
            </div>
          </div>
        </div>
      </div>

    </div>

    <!-- Context Menu -->
    <div 
      v-if="contextMenu.visible" 
      class="context-menu" 
      :style="{ top: contextMenu.y + 'px', left: contextMenu.x + 'px' }"
    >
      <div class="menu-item" @click="setAsDefault">
        <i class="fas" :class="store.categoryDefaults[contextMenu.groupTitle] === contextMenu.symbolKey ? 'fa-times' : 'fa-check'"></i>
        {{ store.categoryDefaults[contextMenu.groupTitle] === contextMenu.symbolKey ? '取消默认' : '设为默认' }}
      </div>
      <div class="menu-item" @click="setAsHorizontalDefault">
        <i class="fas" :class="store.categoryDefaults[`${contextMenu.groupTitle}_Horizontal`] === contextMenu.symbolKey ? 'fa-times' : 'fa-arrows-alt-h'"></i>
        {{ store.categoryDefaults[`${contextMenu.groupTitle}_Horizontal`] === contextMenu.symbolKey ? '取消水平替换' : '设为水平替换' }}
      </div>
      <div class="menu-item" @click="setAsVerticalDefault">
        <i class="fas" :class="store.categoryDefaults[`${contextMenu.groupTitle}_Vertical`] === contextMenu.symbolKey ? 'fa-times' : 'fa-arrows-alt-v'"></i>
        {{ store.categoryDefaults[`${contextMenu.groupTitle}_Vertical`] === contextMenu.symbolKey ? '取消垂直替换' : '设为垂直替换' }}
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref } from 'vue'
import { PID_SYMBOLS, SYMBOL_GROUPS } from '../utils/symbols'
import { useCanvasStore } from '../stores/canvasStore'

const store = useCanvasStore()
const symbols = PID_SYMBOLS
const groups = SYMBOL_GROUPS

// Initialize open state based on defaultOpen property
const openGroups = ref(groups.map(g => !!g.defaultOpen))

const contextMenu = ref({
  visible: false,
  x: 0,
  y: 0,
  groupTitle: null,
  symbolKey: null
})

const toggleGroup = (index) => {
  openGroups.value[index] = !openGroups.value[index]
}

const getSymbolName = (key) => symbols[key]?.name || key

const handleDragStart = (e, key) => {
  e.dataTransfer.setData('type', key)
  e.dataTransfer.setData('offsetX', e.offsetX)
  e.dataTransfer.setData('offsetY', e.offsetY)
}

const handleContextMenu = (e, groupTitle, key) => {
  e.preventDefault() // Prevent browser context menu
  contextMenu.value = {
    visible: true,
    x: e.clientX,
    y: e.clientY,
    groupTitle,
    symbolKey: key
  }
}

const closeContextMenu = () => {
  contextMenu.value.visible = false
}

const setAsDefault = () => {
  const { groupTitle, symbolKey } = contextMenu.value
  if (groupTitle && symbolKey) {
    if (store.categoryDefaults[groupTitle] === symbolKey) {
      store.setCategoryDefault(groupTitle, null)
    } else {
      store.setCategoryDefault(groupTitle, symbolKey)
    }
  }
  closeContextMenu()
}

const setAsHorizontalDefault = () => {
  const { groupTitle, symbolKey } = contextMenu.value
  if (groupTitle && symbolKey) {
    if (store.categoryDefaults[`${groupTitle}_Horizontal`] === symbolKey) {
      store.setCategoryDefault(`${groupTitle}_Horizontal`, null)
    } else {
      store.setCategoryDefault(`${groupTitle}_Horizontal`, symbolKey)
    }
  }
  closeContextMenu()
}

const setAsVerticalDefault = () => {
  const { groupTitle, symbolKey } = contextMenu.value
  if (groupTitle && symbolKey) {
    if (store.categoryDefaults[`${groupTitle}_Vertical`] === symbolKey) {
      store.setCategoryDefault(`${groupTitle}_Vertical`, null)
    } else {
      store.setCategoryDefault(`${groupTitle}_Vertical`, symbolKey)
    }
  }
  closeContextMenu()
}
</script>

<style scoped>
.sidebar {
  width: var(--sidebar-width);
  background-color: white;
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  user-select: none;
  position: relative;
}

/* ... existing styles ... */
h3 {
  padding: 20px;
  border-bottom: 1px solid var(--border-color);
  font-size: 1.1rem;
  color: #333;
  background-color: #f8f9fa;
  font-weight: 600;
}

.category-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
}

.category-group {
  margin-bottom: 5px;
  border: 1px solid #eee;
  border-radius: 6px;
  overflow: hidden;
}

.category-header {
  padding: 12px 15px;
  background-color: #fff;
  cursor: pointer;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 500;
  color: #444;
  transition: background-color 0.2s;
}

.category-header:hover {
  background-color: #f0f7ff;
  color: var(--primary-color);
}

.category-items {
  padding: 10px;
  background-color: #fafafa;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
  border-top: 1px solid #eee;
}

.model-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 15px 5px;
  border: 1px solid transparent;
  border-radius: 4px;
  cursor: grab;
  background-color: #fff;
  transition: all 0.2s;
  box-shadow: 0 1px 2px rgba(0,0,0,0.05);
  position: relative;
}

.model-item:hover {
  border-color: var(--primary-color);
  background-color: #e3f2fd;
  transform: translateY(-2px);
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}

.model-item.is-default {
  border-color: var(--primary-color);
  background-color: #f0f7ff;
}

.default-check {
  position: absolute;
  bottom: 5px;
  right: 5px;
  color: var(--primary-color);
  font-size: 12px;
}

.default-check-h {
  position: absolute;
  bottom: 5px;
  left: 5px;
  color: #2196F3;
  font-size: 12px;
}

.default-check-v {
  position: absolute;
  top: 5px;
  right: 5px;
  color: #FF9800;
  font-size: 12px;
}

.model-preview {
  width: 50px;
  height: 50px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 8px;
}

.model-name {
  font-size: 0.85rem;
  text-align: center;
  color: #666;
}

.context-menu {
  position: fixed;
  background: white;
  border: 1px solid #ccc;
  box-shadow: 2px 2px 5px rgba(0,0,0,0.2);
  padding: 5px 0;
  z-index: 1000;
  min-width: 120px;
  border-radius: 4px;
}

.menu-item {
  padding: 8px 15px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #333;
}

.menu-item:hover {
  background-color: #f0f7ff;
  color: var(--primary-color);
}
</style>