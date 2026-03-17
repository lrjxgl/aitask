<template>
  <div class="home container">
    <div class="chat-container">
      <div class="messages" ref="messagesContainer">
        <div v-if="agentStore.messages.length === 0" class="empty-state">
          <div class="empty-icon">💬</div>
          <h2>开始新任务</h2>
          <p>输入您的任务，老雷AI万能助手将帮您完成</p>
        </div>
        
        <div
          v-for="(message, index) in agentStore.messages"
          :key="index"
          :class="['message', `message-${message.role}`]"
        >
          <div class="message-header">
            <span class="message-role">{{ message.role === 'user' ? '👤 用户' : '🤖 助手' }}</span>
            <span class="message-actions">
              <button class="btn-delete-message" @click="deleteMessage(index)" title="删除">🗑️</button>
              <span class="message-time">{{ formatTime(message.timestamp) }}</span>
            </span>
          </div>
          <div class="message-content">
            <div v-if="message.files && message.files.length > 0" class="message-files">
              <div v-for="(file, fIndex) in message.files" :key="fIndex" class="file-tag">
                📎 {{ file.name }}
              </div>
            </div>
            <div v-if="typeof message.content === 'string'" class="message-text">
              <MessageText :content="message.content" />
            </div>
            <div v-else class="message-result">
              <ResultDisplay :result="message.content" @use-output-files="handleUseOutputFiles" />
            </div>
          </div>
        </div>
        
        <div v-if="agentStore.isLoading" class="message message-system">
          <div class="loading-indicator">
            <span class="loading"></span>
            <span>正在处理任务...</span>
          </div>
          <div v-if="agentStore.progress" class="progress-info">
            <p><strong>状态：</strong>{{ getStatusText(agentStore.progress.status) }}</p>
            <p v-if="agentStore.progress.message">{{ agentStore.progress.message }}</p>
            <p v-if="agentStore.progress.iteration">
              <strong>迭代次数：</strong>{{ agentStore.progress.iteration }}
            </p>
          </div>
        </div>
      </div>

      <div class="input-area">
        <div v-if="agentStore.uploadedFiles.length > 0" class="uploaded-files">
          <div
            v-for="(file, index) in agentStore.uploadedFiles"
            :key="index"
            class="uploaded-file"
          >
            <span>{{ file.name }}</span>
            <button @click="removeFile(index)" class="remove-btn">×</button>
          </div>
        </div>

        <div v-if="showMentionPopup" class="mention-popup">
          <div 
            v-for="option in mentionOptions" 
            :key="option.value" 
            class="mention-option"
            @click="selectMention(option)"
          >
            <span class="mention-icon">{{ option.icon }}</span>
            <span class="mention-label">{{ option.label }}</span>
          </div>
        </div>

        <div class="input-row">
          <label class="file-upload-btn">
            📎
            <input
              type="file"
              multiple
              @change="handleFileUpload"
              style="display: none"
            />
          </label>
          
          <textarea
            ref="inputRef"
            v-model="taskInput"
            placeholder="输入您的任务..."
            class="task-input"
            @input="handleInput"
            @keydown.enter.exact.prevent="handleSubmit"
            @keydown.escape="closeMentionPopup"
            :disabled="agentStore.isLoading"
          ></textarea>
          
          <button
            v-if="!agentStore.isLoading"
            @click="handleSubmit"
            class="btn btn-primary send-btn"
            :disabled="!taskInput.trim()"
          >
            发送
          </button>
          
          <template v-else>
            <button
              v-if="agentStore.taskStatus === 'processing'"
              @click="handlePause"
              class="btn btn-secondary"
            >
              暂停
            </button>
            <button
              v-else-if="agentStore.taskStatus === 'paused'"
              @click="handleResume"
              class="btn btn-success"
            >
              继续
            </button>
            <button
              @click="handleCancel"
              class="btn btn-danger"
            >
              取消
            </button>
          </template>
        </div>
      </div>
    </div>

    <div class="sidebar">
      <button @click="startNewTask" class="btn btn-primary new-task-btn">
        ➕ 新建任务
      </button>
      
      <div class="card">
        <div class="sessions-list">
          <div
            v-for="session in recentSessions"
            :key="session.session_id"
            class="session-item"
            @click="viewSession(session)"
          >
            <div class="session-item-header">
              <span :class="['session-status-icon', `status-${getSessionStatus(session.status)}`]">●</span>
              <div class="session-title">{{ session.title || '未命名会话' }}</div>
            </div>
            <div class="session-date">{{ formatDate(session.updated_at) }}</div>
          </div>
          <div v-if="recentSessions.length === 0" class="empty-sessions">
            暂无会话
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAgentStore } from '../stores/agent'
import ResultDisplay from '../components/ResultDisplay.vue'
import MessageText from '../components/MessageText.vue'
import { API_BASE } from '../config'

const route = useRoute()
const router = useRouter()

const agentStore = useAgentStore()
const taskInput = ref('')
const messagesContainer = ref(null)
const inputRef = ref(null)
const recentSessions = ref([])

const showMentionPopup = ref(false)
const mentionOptions = [
  { value: '聊天', label: '聊天', icon: '💬' },
  { value: '命令', label: '命令', icon: '⚡' },
  { value: '技能', label: '技能', icon: '✨' },
  { value: '工具', label: '工具', icon: '🔧' },
  { value: 'App', label: 'App', icon: '📱' }
]

const loadRecentSessions = async () => {
  try {
    const res = await fetch(`${API_BASE}/api/sessions`)
    const data = await res.json()
    recentSessions.value = (data.sessions || []).slice(0, 10)
  } catch (error) {
    console.error('Failed to load sessions:', error)
  }
}

const viewSession = async (session) => {
  try {
    const res = await fetch(`${API_BASE}/api/session/${session.session_id}`)
    const data = await res.json()
    if (data && data.messages) {
      agentStore.setMessages(data.messages)
      agentStore.setSessionId(session.session_id)
      scrollToBottom()
    }
  } catch (error) {
    console.error('Failed to load session:', error)
  }
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  return new Date(dateString).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const getSessionStatus = (status) => {
  const statusMap = {
    idle: 'info',
    processing: 'processing',
    paused: 'paused',
    completed: 'success',
    failed: 'error',
    error: 'error',
    cancelled: 'cancelled'
  }
  return statusMap[status] || 'info'
}

onMounted(async () => {
  const sessionId = route.query.session_id
  if (sessionId) {
    try {
      const res = await fetch(`${API_BASE}/api/session/${sessionId}`)
      const data = await res.json()
      if (data && data.messages) {
        agentStore.setMessages(data.messages)
        agentStore.setSessionId(sessionId)
      }
    } catch (error) {
      console.error('Failed to load session:', error)
    }
  }
  await loadRecentSessions()
})

const handleInput = (event) => {
  const value = event.target.value
  const cursorPos = event.target.selectionStart
  const textBeforeCursor = value.substring(0, cursorPos)
  
  if (textBeforeCursor.endsWith('@')) {
    showMentionPopup.value = true
  } else {
    showMentionPopup.value = false
  }
}

const selectMention = (option) => {
  const cursorPos = inputRef.value.selectionStart
  const textBeforeCursor = taskInput.value.substring(0, cursorPos)
  const textAfterCursor = taskInput.value.substring(cursorPos)
  
  const lastAtIndex = textBeforeCursor.lastIndexOf('@')
  const newTextBefore = textBeforeCursor.substring(0, lastAtIndex) + '@' + option.value + ' '
  
  taskInput.value = newTextBefore + textAfterCursor
  showMentionPopup.value = false
  
  nextTick(() => {
    const newCursorPos = newTextBefore.length
    inputRef.value.setSelectionRange(newCursorPos, newCursorPos)
    inputRef.value.focus()
  })
}

const closeMentionPopup = () => {
  showMentionPopup.value = false
}

const handleSubmit = async () => {
  if (!taskInput.value.trim() || agentStore.isLoading) return
  
  const task = taskInput.value
  taskInput.value = ''
  
  try {
    await agentStore.startTask(task)
    scrollToBottom()
  } catch (error) {
    console.error('Task failed:', error)
  }
}

const handlePause = async () => {
  await agentStore.pauseTask()
}

const handleResume = async () => {
  await agentStore.resumeTask()
}

const handleCancel = async () => {
  await agentStore.cancelTask()
}

const handleFileUpload = async (event) => {
  const files = event.target.files
  for (const file of files) {
    try {
      await agentStore.uploadFile(file)
    } catch (error) {
      console.error('File upload failed:', error)
    }
  }
  event.target.value = ''
}

const handleUseOutputFiles = (files) => {
  agentStore.setAttachedFiles(files)
  taskInput.value = '请处理这些文件：'
  taskInput.value = ''
}

const startNewTask = () => {
  agentStore.clearMessages()
  taskInput.value = ''
  window.history.pushState({}, '', '/')
}

const removeFile = (index) => {
  agentStore.removeUploadedFile(index)
}

const deleteMessage = async (index) => {
  agentStore.messages.splice(index, 1)
  
  if (agentStore.currentSessionId) {
    try {
      await fetch(`${API_BASE}/api/session/${agentStore.currentSessionId}/messages`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(agentStore.messages)
      })
    } catch (error) {
      console.error('Failed to sync messages:', error)
    }
  }
}

const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

const formatTime = (timestamp) => {
  return new Date(timestamp).toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit'
  })
}

const getStatusText = (status) => {
  const statusMap = {
    idle: '空闲',
    processing: '处理中',
    paused: '已暂停',
    completed: '已完成',
    failed: '失败',
    error: '错误',
    cancelled: '已取消',
    analyzing: '分析中',
    analyzed: '分析完成',
    executing: '执行中',
    verifying: '验证中',
    generating_tool: '生成工具中',
    fixing_tool: '修复工具中'
  }
  return statusMap[status] || status
}

const getStatusBadge = (status) => {
  const badgeMap = {
    idle: 'info',
    processing: 'warning',
    paused: 'warning',
    completed: 'success',
    failed: 'error',
    error: 'error',
    cancelled: 'error'
  }
  return badgeMap[status] || 'info'
}

watch(() => agentStore.messages.length, () => {
  scrollToBottom()
})

watch(() => route.query.session_id, async (newSessionId) => {
  if (newSessionId) {
    try {
      const res = await fetch(`${API_BASE}/api/session/${newSessionId}`)
      const data = await res.json()
      if (data && data.messages) {
        agentStore.setMessages(data.messages)
        agentStore.setSessionId(newSessionId)
      }
    } catch (error) {
      console.error('Failed to load session:', error)
    }
  } else {
    agentStore.setMessages([])
    agentStore.setSessionId(null)
  }
})
</script>

<style scoped>
.home {
  display: grid;
  grid-template-columns: 1fr 300px;
  gap: 20px;
  height: calc(100vh - 93px);
}

.chat-container {
  display: flex;
  flex-direction: column;
  background: white;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.empty-state h2 {
  margin-bottom: 8px;
  color: var(--text-primary);
}

.input-area {
  border-top: 1px solid var(--border-color);
  padding: 16px;
  position: relative;
}

.mention-popup {
  position: absolute;
  bottom: 100%;
  left: 16px;
  right: 16px;
  background: var(--bg-color);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  display: flex;
  gap: 8px;
  padding: 8px;
  margin-bottom: 8px;
  z-index: 100;
}

.mention-option {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  background: var(--card-bg);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid var(--border-color);
}

.mention-option:hover {
  background: var(--primary-color);
  color: white;
  border-color: var(--primary-color);
}

.mention-icon {
  font-size: 16px;
}

.mention-label {
  font-size: 13px;
  font-weight: 500;
}

.uploaded-files {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.uploaded-file {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: var(--bg-color);
  border-radius: 6px;
  font-size: 13px;
}

.remove-btn {
  background: none;
  border: none;
  cursor: pointer;
  color: var(--error-color);
  font-size: 18px;
  padding: 0;
  line-height: 1;
}

.input-row {
  display: flex;
  gap: 12px;
  align-items: flex-end;
}

.file-upload-btn {
  padding: 10px;
  cursor: pointer;
  font-size: 20px;
  border-radius: 8px;
  transition: background 0.2s;
}

.file-upload-btn:hover {
  background: var(--bg-color);
}

.task-input {
  flex: 1;
  min-height: 44px;
  max-height: 120px;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-size: 14px;
  resize: none;
  font-family: inherit;
}

.task-input:focus {
  outline: none;
  border-color: var(--primary-color);
}

.send-btn {
  min-width: 80px;
}

.sidebar {
  display: flex;
  flex-direction: column;
  gap: 16px;
  overflow-y: auto;
}

.new-task-btn {
  width: 100%;
  padding: 12px;
  font-size: 16px;
}

.tools-list {
  margin-top: 12px;
}

.tool-item {
  padding: 12px;
  background: var(--bg-color);
  border-radius: 8px;
  margin-bottom: 8px;
}

.tool-name {
  font-weight: 600;
  margin-bottom: 4px;
}

.tool-desc {
  font-size: 13px;
  color: var(--text-secondary);
}

.empty-tools {
  text-align: center;
  padding: 20px;
  color: var(--text-secondary);
}

.sessions-list {
  margin-top: 12px;
  max-height: 400px;
  overflow-y: auto;
}

.session-item {
  padding: 12px;
  background: var(--bg-color);
  border-radius: 8px;
  margin-bottom: 8px;
  cursor: pointer;
  transition: background-color 0.2s;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.session-item:hover {
  background: var(--hover-bg);
}

.session-item-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.session-title {
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
}

.session-date {
  font-size: 12px;
  color: var(--text-secondary);
}

.session-status-icon {
  margin-right: 8px;
}

.session-status-icon.status-info {
  color: #909399;
}

.session-status-icon.status-processing {
  color: #E6A23C;
}

.session-status-icon.status-paused {
  color: #409EFF;
}

.session-status-icon.status-success {
  color: #67C23A;
}

.session-status-icon.status-error {
  color: #F56C6C;
}

.session-status-icon.status-cancelled {
  color: #909399;
}

.empty-sessions {
  text-align: center;
  padding: 20px;
  color: var(--text-secondary);
}

.status-info {
  margin-top: 12px;
}

.status-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
}

.status-label {
  color: var(--text-secondary);
}

.status-value {
  font-family: monospace;
  font-size: 13px;
}

.loading-indicator {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-info {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
  font-size: 13px;
}

.progress-info p {
  margin-bottom: 4px;
}

.message-files {
  margin-bottom: 8px;
}

.file-tag {
  display: inline-block;
  padding: 4px 8px;
  background: rgba(59, 130, 246, 0.1);
  border-radius: 4px;
  font-size: 12px;
  margin-right: 4px;
}

.message-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 13px;
}

.message-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.btn-delete-message {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 14px;
  padding: 2px 4px;
  opacity: 0.5;
  transition: opacity 0.2s;
}

.btn-delete-message:hover {
  opacity: 1;
}

.message-role {
  font-weight: 600;
}

.message-time {
  color: var(--text-secondary);
}

.message-content {
  line-height: 1.6;
}

.message-text {
  white-space: pre-wrap;
}
</style>
