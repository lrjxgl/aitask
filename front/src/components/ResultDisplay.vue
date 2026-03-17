<template>
  <div class="result-display">
    <div v-if="result.success" class="result-success">
      <div class="result-header">
        <span class="success-icon">✅</span>
        <span>任务完成</span>
      </div>
      
      <div v-if="result.response" class="result-response">
        <MessageText :content="result.response" />
      </div>
      
      <div v-if="result.files && result.files.length > 0" class="result-files">
        <h4>输出文件</h4>
        <div class="files-list">
          <div 
            v-for="file in result.files" 
            :key="file.path || file.url" 
            class="file-item"
            :class="{ 'file-item-image': isImageFile(file.name || file.url) }"
          >
            <div v-if="isImageFile(file.name || file.url)" class="file-preview image-preview" @click="openImageModal(file)">
              <img :src="getFileUrl(file)" :alt="file.name" />
              <div class="preview-hint">点击放大</div>
            </div>
            <div v-else-if="isVideoFile(file.name || file.url)" class="video-preview">
              <video  :src="getFileUrl(file)" controls></video>
            </div>
            <div v-else-if="isAudioFile(file.name || file.url)" class="file-preview audio-preview">
              <audio :src="getFileUrl(file)" controls></audio>
               
            </div>
            <div v-else class="file-preview file-icon-preview">
              <div class="file-icon">{{ getFileIcon(file.name || file.url) }}</div>
            </div>
            <div class="file-info">
              <span class="file-name">{{ file.name || getFileName(file.url || file.path) }}</span>
              <a :href="getFileUrl(file)" :download="file.name" class="download-btn" title="下载文件">
                📥
              </a>
            </div>
          </div>
        </div>
        <div class="continue-actions">
          <button class="continue-btn" @click="useOutputFiles">
            📎 使用输出文件继续处理
          </button>
        </div>
      </div>
      
      <div v-if="result.task_log && result.task_log.length > 0" class="task-log">
        <h4>执行过程</h4>
        <div v-for="(log, index) in result.task_log" :key="index" class="log-item">
          <span class="log-step">{{ index + 1 }}.</span>
          <span class="log-content">{{ log }}</span>
        </div>
      </div>
    </div>
    
    <div v-else class="result-error">
      <div class="result-header">
        <span class="error-icon">❌</span>
        <span>任务失败</span>
      </div>
      <div class="error-message">{{ result.error || result.response || '未知错误' }}</div>
    </div>

    <div v-if="imageModalVisible" class="image-modal" @click="closeImageModal">
      <div class="image-modal-content" @click.stop>
        <img :src="imageModalUrl" :alt="imageModalName" />
        <div class="image-modal-info">
          <span>{{ imageModalName }}</span>
        </div>
        <button class="image-modal-close" @click="closeImageModal">×</button>
        <a :href="imageModalUrl" :download="imageModalName" class="image-modal-download" title="下载">
          📥 下载
        </a>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import MessageText from './MessageText.vue'

const props = defineProps({
  result: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['use-output-files'])

const imageModalVisible = ref(false)
const imageModalUrl = ref('')
const imageModalName = ref('')

const getFileUrl = (file) => {
  if (!file) return ''
  const url = file.url || file.path || file
  if (typeof url === 'string' && url.startsWith('http')) {
    return url
  }
  return `/api/file?path=${encodeURIComponent(url)}`
}

const getFileName = (filePath) => {
  if (!filePath) return 'file'
  const parts = String(filePath).split(/[/\\]/)
  return parts[parts.length - 1] || 'file'
}

const isImageFile = (filename) => {
  if (!filename) return false
  const ext = String(filename).toLowerCase().split('.').pop()
  return ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg'].includes(ext)
}

const isVideoFile = (filename) => {
  if (!filename) return false
  const ext = String(filename).toLowerCase().split('.').pop()
  return ['mp4', 'webm', 'ogg', 'mov', 'avi', 'mkv', 'wmv', 'flv'].includes(ext)
}

const isAudioFile = (filename) => {
  if (!filename) return false
  const ext = String(filename).toLowerCase().split('.').pop()
  return ['mp3', 'wav', 'ogg', 'aac', 'flac', 'm4a', 'wma'].includes(ext)
}

const getFileIcon = (filename) => {
  if (!filename) return '📁'
  const ext = String(filename).toLowerCase().split('.').pop()
  const icons = {
    'pdf': '📄',
    'doc': '📝', 'docx': '📝',
    'xls': '📊', 'xlsx': '📊',
    'ppt': '📽️', 'pptx': '📽️',
    'zip': '📦', 'rar': '📦', '7z': '📦',
    'txt': '📃',
    'json': '📋',
    'py': '🐍',
    'js': '📜',
    'html': '🌐',
    'css': '🎨'
  }
  return icons[ext] || '📁'
}

const openImageModal = (file) => {
  imageModalUrl.value = getFileUrl(file)
  imageModalName.value = file.name || getFileName(file.url || file.path)
  imageModalVisible.value = true
}

const closeImageModal = () => {
  imageModalVisible.value = false
  imageModalUrl.value = ''
  imageModalName.value = ''
}

const useOutputFiles = () => {
  if (props.result.files && props.result.files.length > 0) {
    emit('use-output-files', props.result.files)
  }
}
</script>

<style scoped>
.result-display {
  padding: 12px;
}

.result-success {
  color: #333;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  font-weight: 500;
}

.success-icon {
  font-size: 1.2em;
}

.error-icon {
  font-size: 1.2em;
}

.result-response {
  margin-bottom: 16px;
  line-height: 1.6;
}

.result-files {
  margin-top: 16px;
}

.result-files h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #666;
}

.files-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.file-item {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 8px;
  background: #fafafa;
}

.file-item-image {
  width: 50%;
  margin: 0 auto;
}

.file-preview {
  width: 100%;
  height: 100px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  overflow: hidden;
  background: #f0f0f0;
}

.file-preview.image-preview {
  cursor: pointer;
}

.file-preview.image-preview:hover .preview-hint {
  opacity: 1;
}

.file-preview.image-preview .preview-hint {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  background: rgba(0, 0, 0, 0.6);
  color: white;
  font-size: 12px;
  padding: 4px;
  text-align: center;
  opacity: 0;
  transition: opacity 0.2s;
}

.image-preview {
  position: relative;
}

.file-preview img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.video-preview {
  width: 100%;
  height: 240px;
  border-radius: 4px;
  overflow: hidden;
  background: #f0f0f0;
}

.video-preview video {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.file-icon {
  font-size: 48px;
}

.file-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.file-name {
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.download-btn {
  font-size: 14px;
  text-decoration: none;
}

.continue-actions {
  margin-top: 12px;
}

.continue-btn {
  padding: 8px 16px;
  background: #007bff;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}

.continue-btn:hover {
  background: #0056b3;
}

.task-log {
  margin-top: 16px;
  padding: 12px;
  background: #f5f5f5;
  border-radius: 8px;
}

.task-log h4 {
  margin: 0 0 8px 0;
  font-size: 14px;
  color: #666;
}

.log-item {
  display: flex;
  gap: 8px;
  padding: 4px 0;
  font-size: 13px;
}

.log-step {
  color: #999;
}

.result-error {
  color: #d32f2f;
}

.error-message {
  margin-top: 8px;
  padding: 12px;
  background: #ffebee;
  border-radius: 8px;
}

.image-modal {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.9);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.image-modal-content {
  position: relative;
  max-width: 90%;
  max-height: 90%;
}

.image-modal-content img {
  max-width: 100%;
  max-height: 80vh;
  object-fit: contain;
  border-radius: 4px;
}

.image-modal-info {
  color: white;
  text-align: center;
  padding: 12px;
  font-size: 14px;
}

.image-modal-close {
  position: absolute;
  top: -40px;
  right: 0;
  background: none;
  border: none;
  color: white;
  font-size: 32px;
  cursor: pointer;
  padding: 4px 12px;
}

.image-modal-download {
  position: absolute;
  top: -40px;
  left: 0;
  color: white;
  text-decoration: none;
  font-size: 14px;
  padding: 8px 12px;
}

.image-modal-download:hover {
  text-decoration: underline;
}
</style>
