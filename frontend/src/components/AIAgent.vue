<template>
  <div class="ai-agent-container">
    <!-- Floating Button (Siri-like) -->
    <div 
      class="agent-orb" 
      :class="{ 'active': isOpen, 'processing': isProcessing }"
      @click="toggleChat"
      ref="orbRef"
    >
      <div class="orb-core"></div>
      <div class="orb-glow"></div>
      <i class="fas fa-robot agent-icon" v-if="!isProcessing"></i>
      <i class="fas fa-circle-notch fa-spin agent-icon" v-else></i>
    </div>

    <!-- Chat Interface -->
    <transition name="fade-slide">
      <div v-if="isOpen" class="chat-window">
        <div class="chat-header">
          <div class="header-title">
            <i class="fas fa-sparkles"></i>
            <span>PID Agent</span>
          </div>
          <button class="close-btn" @click="isOpen = false">
            <i class="fas fa-times"></i>
          </button>
        </div>
        
        <div class="chat-messages" ref="messagesRef">
          <div v-if="messages.length === 0" class="empty-state">
            <i class="fas fa-comment-dots"></i>
            <p>你好！我是您的 PID 图纸助手。<br>您可以让我帮您修改组件、统计数量或移动位置。</p>
          </div>
          
          <div 
            v-for="(msg, index) in messages" 
            :key="index" 
            class="message"
            :class="msg.role"
          >
            <div class="message-avatar" v-if="msg.role === 'assistant'">
              <div class="avatar-circle ai">AI</div>
            </div>
            <div class="message-content">
              {{ msg.content }}
            </div>
            <div class="message-avatar" v-if="msg.role === 'user'">
              <div class="avatar-circle user">You</div>
            </div>
          </div>
          
          <div v-if="isProcessing" class="message assistant processing-msg">
            <div class="message-avatar">
              <div class="avatar-circle ai">AI</div>
            </div>
            <div class="message-content typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>

        <div class="chat-input">
          <input 
            v-model="inputMessage" 
            @keyup.enter="sendMessage"
            placeholder="输入指令，例如：把所有开关改成连接器..."
            :disabled="isProcessing"
            ref="inputRef"
          >
          <button @click="sendMessage" :disabled="!inputMessage.trim() || isProcessing">
            <i class="fas fa-paper-plane"></i>
          </button>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, nextTick, watch } from 'vue'
import { useCanvasStore } from '../stores/canvasStore'
import axios from 'axios'

const store = useCanvasStore()
const isOpen = ref(false)
const isProcessing = ref(false)
const inputMessage = ref('')
const messages = ref([])
const messagesRef = ref(null)
const inputRef = ref(null)

// Focus input when chat opens
watch(isOpen, async (val) => {
  if (val) {
    await nextTick()
    inputRef.value?.focus()
    scrollToBottom()
  }
})

const scrollToBottom = async () => {
  await nextTick()
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
  }
}

const toggleChat = () => {
  isOpen.value = !isOpen.value
}

const sendMessage = async () => {
  const content = inputMessage.value.trim()
  if (!content || isProcessing.value) return

  // Add user message
  messages.value.push({
    role: 'user',
    content: content
  })
  
  inputMessage.value = ''
  isProcessing.value = true
  scrollToBottom()

  try {
    // Prepare payload with current state context
    const payload = {
      command: content,
      detection_boxes: store.elements.map(el => ({
        id: el.id,
        category: el.type, // Map internal type to category
        bbox: [el.x, el.y, el.x + el.width, el.y + el.height],
        score: 1.0, // Mock score for manually added items
        ocr_text: el.name // Send name to backend
      })),
      lines: store.lines.map(l => ({
        id: l.id,
        points: l.points,
        thickness: l.strokeWidth
      }))
    }

    const response = await axios.post('/api/command', payload)
    
    if (response.data.success) {
      // Add AI response
      messages.value.push({
        role: 'assistant',
        content: response.data.message || '操作已完成'
      })

      // Update state if needed
      if (response.data.result) {
        // Here we might need to reconcile backend state with frontend state
        // For now, let's assume the backend returns the full updated list
        // and we might need to map it back to frontend structure.
        // NOTE: This is a simplified integration. 
        // Real implementation requires careful mapping between backend 'boxes' and frontend 'elements'
        
        if (response.data.result.detection_boxes) {
           updateElementsFromBackend(response.data.result.detection_boxes)
        }
      }
    } else {
      messages.value.push({
        role: 'assistant',
        content: `抱歉，出现错误: ${response.data.message}`
      })
    }
  } catch (error) {
    console.error('AI Chat Error:', error)
    messages.value.push({
      role: 'assistant',
      content: '抱歉，无法连接到 AI 服务。'
    })
  } finally {
    isProcessing.value = false
    scrollToBottom()
  }
}

const updateElementsFromBackend = (backendBoxes) => {
  // Convert backend boxes format back to frontend elements
  // Backend: { bbox: [x1, y1, x2, y2], category: 'switch', ... }
  // Frontend: { x, y, width, height, type: 'switch', ... }
  
  const newElements = backendBoxes.map(box => {
    const x = box.bbox[0]
    const y = box.bbox[1]
    const w = box.bbox[2] - box.bbox[0]
    const h = box.bbox[3] - box.bbox[1]
    
    return {
      id: box.id || crypto.randomUUID(),
      type: box.category,
      name: box.ocr_text, // Map backend name
      x: x,
      y: y,
      width: w,
      height: h,
      rotation: box.rotation || 0,
      // Preserve other props if matched by ID, otherwise default
    }
  })
  
  // Update store (careful not to lose selection or other UI state)
  store.elements = newElements
  
  // Re-bind lines to elements (in case new elements were added/moved)
  store.bindLinesToElements()
}
</script>

<style scoped>
.ai-agent-container {
  position: fixed;
  bottom: 30px;
  right: 30px;
  z-index: 9999;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Helvetica, Arial, sans-serif;
}

/* Siri-like Orb */
.agent-orb {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: linear-gradient(135deg, #ff4500 0%, #ff6b35 100%);
  box-shadow: 0 8px 32px rgba(255, 69, 0, 0.3);
  display: flex;
  justify-content: center;
  align-items: center;
  cursor: pointer;
  position: relative;
  transition: all 0.4s cubic-bezier(0.25, 1, 0.5, 1);
  backdrop-filter: blur(10px);
}

.agent-orb:hover {
  transform: scale(1.05);
  box-shadow: 0 12px 40px rgba(255, 69, 0, 0.5);
}

.agent-orb.active {
  transform: scale(0.9);
}

.agent-icon {
  color: white;
  font-size: 28px;
  z-index: 2;
}

/* Pulsing Animation */
.orb-glow {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  border-radius: 50%;
  background: inherit;
  filter: blur(15px);
  opacity: 0.6;
  z-index: 1;
  animation: pulse 3s infinite ease-in-out;
}

@keyframes pulse {
  0% { transform: scale(1); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 0.3; }
  100% { transform: scale(1); opacity: 0.6; }
}

/* Chat Window - Apple Style */
.chat-window {
  position: absolute;
  bottom: 90px;
  right: 0;
  width: 720px;
  height: 950px;
  max-height: 80vh;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  border-radius: 24px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15), 0 0 1px rgba(0, 0, 0, 0.1);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.5);
  transform-origin: bottom right;
}

.chat-header {
  padding: 18px 24px;
  background: rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(10px);
  color: #1d1d1f;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  z-index: 10;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
  font-size: 17px;
  letter-spacing: -0.02em;
}

.header-title i {
  color: #ff4500;
  font-size: 18px;
}

.close-btn {
  background: rgba(0, 0, 0, 0.05);
  border: none;
  color: #86868b;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  transition: all 0.2s;
}

.close-btn:hover {
  background: rgba(0, 0, 0, 0.1);
  color: #1d1d1f;
}

.chat-messages {
  flex: 1;
  padding: 20px;
  overflow-y: auto;
  background-color: transparent;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.empty-state {
  text-align: center;
  color: #86868b;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 100%; /* 确保占据整个父容器高度 */
  padding: 0 20px;
}

.empty-state i {
  font-size: 48px;
  margin-bottom: 16px;
  color: #d2d2d7;
}

.empty-state p {
  font-size: 15px;
  line-height: 1.5;
}

.message {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  max-width: 85%;
  animation: slideIn 0.3s cubic-bezier(0.2, 0.9, 0.3, 1);
}

@keyframes slideIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.message.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.message.assistant {
  align-self: flex-start;
}

.message-content {
  padding: 12px 16px;
  border-radius: 20px;
  font-size: 15px;
  line-height: 1.4;
  word-wrap: break-word;
  box-shadow: 0 2px 8px rgba(0,0,0,0.02);
}

.message.user .message-content {
  background: linear-gradient(135deg, #ff4500 0%, #ff6b35 100%);
  color: white;
  border-bottom-right-radius: 4px;
}

.message.assistant .message-content {
  background-color: #f2f2f7; /* Apple gray */
  color: #1d1d1f;
  border-bottom-left-radius: 4px;
}

.avatar-circle {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  justify-content: center;
  align-items: center;
  font-size: 11px;
  font-weight: 600;
  color: white;
  box-shadow: 0 2px 6px rgba(0,0,0,0.1);
}

.avatar-circle.ai {
  background: linear-gradient(135deg, #8E2DE2, #4A00E0);
}

.avatar-circle.user {
  background-color: #86868b;
}

/* Typing Indicator */
.typing-indicator span {
  display: inline-block;
  width: 6px;
  height: 6px;
  background-color: #86868b;
  border-radius: 50%;
  margin: 0 2px;
  animation: bounce 1.4s infinite ease-in-out both;
}

.typing-indicator span:nth-child(1) { animation-delay: -0.32s; }
.typing-indicator span:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

.chat-input {
  padding: 16px 20px;
  background: rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(10px);
  border-top: 1px solid rgba(0, 0, 0, 0.05);
  display: flex;
  gap: 12px;
  align-items: center;
}

.chat-input input {
  flex: 1;
  padding: 12px 18px;
  background-color: rgba(0, 0, 0, 0.05);
  border: 1px solid transparent;
  border-radius: 24px;
  outline: none;
  font-size: 15px;
  transition: all 0.2s;
  color: #1d1d1f;
}

.chat-input input::placeholder {
  color: #86868b;
}

.chat-input input:focus {
  background-color: #fff;
  border-color: rgba(255, 69, 0, 0.3);
  box-shadow: 0 0 0 4px rgba(255, 69, 0, 0.1);
}

.chat-input button {
  background: #ff4500;
  color: white;
  border: none;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  justify-content: center;
  align-items: center;
  transition: all 0.2s;
  box-shadow: 0 4px 12px rgba(255, 69, 0, 0.3);
}

.chat-input button:hover {
  transform: scale(1.05);
  box-shadow: 0 6px 16px rgba(255, 69, 0, 0.4);
}

.chat-input button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
  background: #d2d2d7;
}

/* Transitions */
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.4s cubic-bezier(0.25, 1, 0.5, 1);
}

.fade-slide-enter-from,
.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(40px) scale(0.95);
}

/* Night Mode Support */
:global(.night-mode) .chat-window {
  background: rgba(30, 30, 30, 0.85);
  border-color: rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.4), 0 0 1px rgba(255, 255, 255, 0.1);
}

:global(.night-mode) .chat-header {
  background: rgba(30, 30, 30, 0.5);
  color: #f5f5f7;
  border-bottom-color: rgba(255, 255, 255, 0.1);
}

:global(.night-mode) .chat-input {
  background: rgba(30, 30, 30, 0.6);
  border-top-color: rgba(255, 255, 255, 0.1);
}

:global(.night-mode) .chat-input input {
  background-color: rgba(255, 255, 255, 0.1);
  color: #fff;
}

:global(.night-mode) .chat-input input::placeholder {
  color: #86868b;
}

:global(.night-mode) .chat-input input:focus {
  background-color: rgba(255, 255, 255, 0.15);
  border-color: rgba(255, 69, 0, 0.5);
}

:global(.night-mode) .message.assistant .message-content {
  background-color: #2c2c2e;
  color: #f5f5f7;
}

:global(.night-mode) .close-btn {
  color: #a1a1a6;
}

:global(.night-mode) .close-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
}

:global(.night-mode) .empty-state i {
  color: #48484a;
}
</style>