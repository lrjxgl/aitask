<template>
  <div class="result-item-display">
    <div v-if="isImage" class="media-preview">
      <img :src="mediaUrl" :alt="result.filename" />
    </div>
    
    <div v-else-if="isVideo" class="media-preview">
      <video :src="mediaUrl" controls></video>
    </div>
    
    <div v-else-if="isAudio" class="media-preview">
      <audio :src="mediaUrl" controls></audio>
    </div>
    
    <div v-else-if="isFile" class="file-result">
      <span class="file-icon">📄</span>
      <span class="file-name">{{ result.filename || result.name || '文件' }}</span>
      <a v-if="downloadUrl" :href="downloadUrl" download class="btn btn-secondary btn-sm">
        下载
      </a>
    </div>
    
    <div v-else-if="isString" class="text-result">
      {{ result }}
    </div>
    
    <div v-else-if="isObject" class="object-result">
      <pre>{{ JSON.stringify(result, null, 2) }}</pre>
    </div>
    
    <div v-else class="unknown-result">
      无法显示的结果
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { fileAPI } from '../services/api'

const props = defineProps({
  result: {
    type: [Object, String, Number, Boolean, Array],
    default: null
  }
})

const isImage = computed(() => {
  if (!props.result || typeof props.result !== 'object') return false
  const ext = getFileExtension(props.result.filename || props.result.name || '')
  return ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg'].includes(ext)
})

const isVideo = computed(() => {
  if (!props.result || typeof props.result !== 'object') return false
  const ext = getFileExtension(props.result.filename || props.result.name || '')
  return ['mp4', 'webm', 'ogg', 'mov'].includes(ext)
})

const isAudio = computed(() => {
  if (!props.result || typeof props.result !== 'object') return false
  const ext = getFileExtension(props.result.filename || props.result.name || '')
  return ['mp3', 'wav', 'ogg', 'm4a'].includes(ext)
})

const isFile = computed(() => {
  if (!props.result || typeof props.result !== 'object') return false
  return !!(props.result.filename || props.result.name || props.result.path)
})

const isString = computed(() => {
  return typeof props.result === 'string'
})

const isObject = computed(() => {
  return typeof props.result === 'object' && props.result !== null
})

const mediaUrl = computed(() => {
  if (!props.result) return ''
  const filename = props.result.filename || props.result.name
  if (filename) {
    return fileAPI.getUrl(filename)
  }
  return props.result.url || ''
})

const downloadUrl = computed(() => {
  if (!props.result) return ''
  const filename = props.result.filename || props.result.name
  if (filename) {
    return fileAPI.getUrl(filename)
  }
  return props.result.url || ''
})

function getFileExtension(filename) {
  if (!filename) return ''
  const parts = filename.split('.')
  return parts.length > 1 ? parts.pop().toLowerCase() : ''
}
</script>

<style scoped>
.result-item-display {
  font-size: 14px;
}

.media-preview {
  margin: 8px 0;
}

.media-preview img {
  max-width: 100%;
  border-radius: 8px;
}

.media-preview video {
  max-width: 100%;
  border-radius: 8px;
}

.media-preview audio {
  width: 100%;
}

.file-result {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: var(--bg-color);
  border-radius: 8px;
}

.file-icon {
  font-size: 24px;
}

.file-name {
  flex: 1;
  font-weight: 500;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 12px;
}

.text-result {
  white-space: pre-wrap;
  word-break: break-word;
}

.object-result {
  overflow-x: auto;
}

.object-result pre {
  margin: 0;
  padding: 12px;
  background: #1e293b;
  color: #e2e8f0;
  border-radius: 8px;
  font-size: 12px;
}

.unknown-result {
  color: var(--text-secondary);
  font-style: italic;
}
</style>
