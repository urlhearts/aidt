<template>
  <div class="modal-overlay" @click.self="$emit('close')">
    <div class="modal-content">
      <div class="modal-header">
        <h3>选择新图形</h3>
        <button class="close-btn" @click="$emit('close')">&times;</button>
      </div>
      <div class="modal-body">
        <div v-for="(group, index) in groups" :key="index" class="symbol-group">
          <h4>{{ group.title }}</h4>
          <div class="symbol-grid">
            <div 
              v-for="key in group.items" 
              :key="key" 
              class="symbol-item"
              @click="$emit('select', key)"
              :title="getSymbolName(key)"
            >
              <div class="symbol-preview">
                <svg :viewBox="`0 0 ${symbols[key].width} ${symbols[key].height}`" width="30" height="30" v-html="symbols[key].svg"></svg>
              </div>
              <div class="symbol-name">{{ symbols[key].name }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { PID_SYMBOLS, SYMBOL_GROUPS } from '../utils/symbols'

const symbols = PID_SYMBOLS
const groups = SYMBOL_GROUPS
const searchQuery = ref('')

const getSymbolName = (key) => symbols[key]?.name || key

const filteredGroups = computed(() => {
  if (!searchQuery.value.trim()) return groups
  
  const query = searchQuery.value.toLowerCase()
  
  return groups.map(group => {
    // Filter items in the group
    const filteredItems = group.items.filter(key => {
      const name = getSymbolName(key)
      return name.toLowerCase().includes(query)
    })
    
    // Return group only if it has matching items
    if (filteredItems.length > 0) {
      return {
        ...group,
        items: filteredItems
      }
    }
    return null
  }).filter(g => g !== null)
})
</script>

<style scoped>
.search-bar {
  padding: 10px 20px;
  border-bottom: 1px solid #eee;
  display: flex;
  align-items: center;
  background-color: #f9f9f9;
}

.search-bar i {
  color: #999;
  margin-right: 10px;
}

.search-bar input {
  flex: 1;
  border: 1px solid #ddd;
  border-radius: 4px;
  padding: 8px 12px;
  font-size: 14px;
  outline: none;
}

.search-bar input:focus {
  border-color: #2196F3;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: rgba(0, 0, 0, 0.5);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 2000;
}

.modal-content {
  background-color: white;
  width: 800px;
  max-height: 80vh;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.modal-header {
  padding: 15px 20px;
  border-bottom: 1px solid #eee;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.modal-header h3 {
  margin: 0;
  font-size: 18px;
  color: #333;
}

.close-btn {
  background: none;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: #666;
}

.modal-body {
  padding: 20px;
  overflow-y: auto;
  flex: 1;
}

.symbol-group {
  margin-bottom: 20px;
}

.symbol-group h4 {
  margin: 0 0 10px 0;
  font-size: 14px;
  color: #666;
  border-bottom: 1px solid #f0f0f0;
  padding-bottom: 5px;
}

.symbol-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 10px;
}

.symbol-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 10px;
  border: 1px solid #eee;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
}

.symbol-item:hover {
  border-color: var(--primary-color);
  background-color: #f0f7ff;
  transform: translateY(-2px);
}

.symbol-preview {
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  height: 40px;
}

.symbol-name {
  font-size: 12px;
  text-align: center;
  color: #333;
}
</style>
