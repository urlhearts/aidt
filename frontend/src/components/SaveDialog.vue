<template>
  <Teleport to="body">
    <div v-if="visible" class="modal-overlay" @click.self="close">
      <div class="modal-content">
        <div class="modal-header">
          <h3>{{ mode === 'save' ? '保存图纸' : '导出图纸' }}</h3>
        </div>
        
        <div class="modal-body">
          <div class="form-group">
            <label>名称</label>
            <input 
              type="text" 
              v-model="filename" 
              placeholder="输入文件名"
              ref="nameInput"
              @keyup.enter="save"
            >
          </div>
          
          <div class="form-group">
            <label>格式</label>
            <div class="format-options">
              <div 
                v-if="mode === 'save'"
                class="format-option" 
                :class="{ active: format === 'pid' }"
                @click="format = 'pid'"
              >
                <div class="icon"><i class="fas fa-project-diagram"></i></div>
                <div class="text">
                  <span class="ext">PID</span>
                  <span class="desc">项目文件</span>
                </div>
              </div>
              
              <div 
                v-if="mode === 'save'"
                class="format-option" 
                :class="{ active: format === 'json' }"
                @click="format = 'json'"
              >
                <div class="icon"><i class="fas fa-code"></i></div>
                <div class="text">
                  <span class="ext">JSON</span>
                  <span class="desc">源码</span>
                </div>
              </div>

              <div 
                v-if="mode === 'export' && !isVsd"
                class="format-option" 
                :class="{ active: format === 'json' }"
                @click="format = 'json'"
              >
                <div class="icon"><i class="fas fa-code"></i></div>
                <div class="text">
                  <span class="ext">JSON</span>
                  <span class="desc">数据文件</span>
                </div>
              </div>

               <div 
                v-if="mode === 'export' && !isVsd"
                class="format-option" 
                :class="{ active: format === 'pdf' }"
                @click="format = 'pdf'"
              >
                <div class="icon"><i class="fas fa-file-pdf"></i></div>
                <div class="text">
                  <span class="ext">PDF</span>
                  <span class="desc">文档</span>
                </div>
              </div>
              
              <div 
                v-if="mode === 'export' && !isVsd"
                class="format-option" 
                :class="{ active: format === 'dwg' }"
                @click="format = 'dwg'"
              >
                <div class="icon"><i class="fas fa-file-contract"></i></div>
                <div class="text">
                  <span class="ext">DWG</span>
                  <span class="desc">CAD图纸</span>
                </div>
              </div>

              <div 
                v-if="mode === 'export' && !isVsd"
                class="format-option" 
                :class="{ active: format === 'dxf' }"
                @click="format = 'dxf'"
              >
                <div class="icon"><i class="fas fa-file-alt"></i></div>
                <div class="text">
                  <span class="ext">DXF</span>
                  <span class="desc">通用CAD</span>
                </div>
              </div>

              <div 
                v-if="mode === 'export' && !isVsd"
                class="format-option" 
                :class="{ active: format === 'csv' }"
                @click="format = 'csv'"
              >
                <div class="icon"><i class="fas fa-network-wired"></i></div>
                <div class="text">
                  <span class="ext">KG</span>
                  <span class="desc">知识图谱</span>
                </div>
              </div>

              <div 
                v-if="mode === 'export' && isVsd"
                class="format-option" 
                :class="{ active: format === 'xlsx' }"
                @click="format = 'xlsx'"
              >
                <div class="icon"><i class="fas fa-file-excel"></i></div>
                <div class="text">
                  <span class="ext">XLSX</span>
                  <span class="desc">Excel表格</span>
                </div>
              </div>
            </div>
          </div>
        </div>
        
        <div class="modal-footer">
          <button class="btn-cancel" @click="close">取消</button>
          <button class="btn-save" @click="save">{{ mode === 'save' ? '保存' : '导出' }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch, nextTick, computed } from 'vue'
import { useCanvasStore } from '../stores/canvasStore'

const props = defineProps({
  visible: Boolean,
  defaultName: String,
  mode: {
    type: String,
    default: 'save'
  }
})

const store = useCanvasStore()
const isVsd = computed(() => {
  return store.pages.length > 0 && store.pages[0].is_vsd
})

const emit = defineEmits(['close', 'save'])

const filename = ref('')
const format = ref('pid')
const nameInput = ref(null)

watch(() => props.visible, (newVal) => {
  if (newVal) {
    filename.value = props.defaultName || `PID_Drawing_${new Date().toISOString().slice(0,10)}`
    if (props.mode === 'save') {
      format.value = 'pid'
    } else {
      format.value = isVsd.value ? 'xlsx' : 'dwg'
    }
    nextTick(() => {
        nameInput.value?.focus()
        nameInput.value?.select()
    })
  }
})

const close = () => {
  emit('close')
}

const save = () => {
  if (!filename.value) {
    alert('请输入文件名')
    return
  }
  emit('save', { name: filename.value, format: format.value })
  close()
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background-color: rgba(0, 0, 0, 0.2);
  backdrop-filter: blur(2px);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 100px;
  z-index: 9999;
}

.modal-content {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(20px);
  width: 460px;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0,0,0,0.15), 0 0 0 1px rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  animation: modal-pop 0.2s ease-out;
  border: 1px solid rgba(255,255,255,0.2);
}

@keyframes modal-pop {
  from { transform: scale(0.95); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

.modal-header {
  padding: 16px 20px;
  border-bottom: 1px solid rgba(0,0,0,0.05);
  display: flex;
  justify-content: center;
}

.modal-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #333;
}

.modal-body {
  padding: 24px 30px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-group label {
  font-size: 13px;
  font-weight: 500;
  color: #666;
  margin-left: 2px;
}

input[type="text"] {
  width: 100%;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
  font-size: 14px;
  outline: none;
  background: white;
  transition: all 0.2s;
  box-shadow: inset 0 1px 2px rgba(0,0,0,0.02);
  box-sizing: border-box;
}

input[type="text"]:focus {
  border-color: #007aff;
  box-shadow: 0 0 0 3px rgba(0,122,255,0.15);
}

.format-options {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.format-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 12px 8px;
  border: 1px solid #eee;
  border-radius: 10px;
  cursor: pointer;
  background: #fcfcfc;
  transition: all 0.2s;
}

.format-option:hover {
  background: #f2f2f2;
  transform: translateY(-1px);
}

.format-option.active {
  background: #e3f2fd;
  border-color: #007aff;
  color: #007aff;
  box-shadow: 0 2px 4px rgba(0,122,255,0.1);
}

.format-option .icon {
  font-size: 22px;
  margin-bottom: 6px;
}

.format-option .text {
  text-align: center;
}

.format-option .ext {
  display: block;
  font-weight: 600;
  font-size: 12px;
}

.format-option .desc {
  display: block;
  font-size: 10px;
  opacity: 0.7;
  margin-top: 2px;
}

.modal-footer {
  padding: 16px 30px;
  border-top: 1px solid rgba(0,0,0,0.05);
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  background: rgba(249, 249, 249, 0.8);
  border-bottom-left-radius: 12px;
  border-bottom-right-radius: 12px;
}

button {
  padding: 8px 20px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.btn-cancel {
  background: #fff;
  border: 1px solid #ddd;
  color: #333;
}

.btn-cancel:hover {
  background: #f5f5f5;
  border-color: #ccc;
}

.btn-save {
  background: linear-gradient(180deg, #007aff, #0062cc);
  color: white;
  box-shadow: 0 1px 2px rgba(0,0,0,0.1);
  border: 1px solid #005cbf;
}

.btn-save:hover {
  background: linear-gradient(180deg, #006bdd, #0056b3);
  box-shadow: 0 2px 4px rgba(0,0,0,0.15);
}
</style>