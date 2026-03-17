<template>
  <div class="message-text-content">
    <template v-for="(block, index) in parsedContent" :key="index">
      <div v-if="block.type === 'text'" class="text-block">{{ block.content }}</div>
      
      <div v-else-if="block.type === 'code'" class="code-block">
        <div class="code-header">
          <span class="code-lang">{{ block.language || 'code' }}</span>
          <div class="code-actions">
            <button v-if="isHtmlCode(block)" class="preview-btn" @click="openPreview(block)">
              预览
            </button>
            <button v-if="isSvgCode(block)" class="preview-btn" @click="openSvgPreview(block)">
              预览
            </button>
            <button class="copy-btn" @click="copyCode(block.content)">复制</button>
          </div>
        </div>
        <pre><code>{{ block.content }}</code></pre>
      </div>
    </template>

    <div v-if="showPreviewModal" class="preview-modal-overlay" @click="closePreview">
      <div class="preview-modal" @click.stop>
        <div class="preview-modal-header">
          <h3>HTML 预览</h3>
          <div class="preview-modal-actions">
            <button class="open-new-btn" @click="openInNewTab">新窗口打开</button>
            <button class="close-btn" @click="closePreview">×</button>
          </div>
        </div>
        <div class="preview-modal-body">
          <iframe 
            :srcdoc="previewContent" 
            class="preview-iframe"
            sandbox="allow-scripts allow-same-origin"
          ></iframe>
        </div>
      </div>
    </div>

    <div v-if="showSvgPreviewModal" class="preview-modal-overlay" @click="closeSvgPreview">
      <div class="preview-modal" @click.stop>
        <div class="preview-modal-header">
          <h3>SVG 预览</h3>
          <div class="preview-modal-actions">
            <button class="open-new-btn" @click="openSvgInNewTab">新窗口打开</button>
            <button class="close-btn" @click="closeSvgPreview">×</button>
          </div>
        </div>
        <div class="preview-modal-body svg-preview-body">
          <div class="svg-container" v-html="svgContent"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  content: {
    type: String,
    required: true
  }
})

const showPreviewModal = ref(false)
const previewContent = ref('')
const showSvgPreviewModal = ref(false)
const svgContent = ref('')

const parsedContent = computed(() => {
  const text = props.content
  const blocks = []
  const codeBlockRegex = /```(\w*)\n?([\s\S]*?)```/g
  
  let lastIndex = 0
  let match
  
  while ((match = codeBlockRegex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      blocks.push({
        type: 'text',
        content: text.slice(lastIndex, match.index)
      })
    }
    
    blocks.push({
      type: 'code',
      language: match[1] || '',
      content: match[2].trim()
    })
    
    lastIndex = match.index + match[0].length
  }
  
  if (lastIndex < text.length) {
    blocks.push({
      type: 'text',
      content: text.slice(lastIndex)
    })
  }
  
  return blocks
})

const isHtmlCode = (block) => {
  const lang = block.language.toLowerCase()
  if (lang === 'html' || lang === 'htm') return true
  
  const content = block.content.trim().toLowerCase()
  return content.startsWith('<!doctype html') || 
         content.startsWith('<html') || 
         (content.includes('<head') && content.includes('<body'))
}

const isSvgCode = (block) => {
  const lang = block.language.toLowerCase()
  if (lang === 'svg') return true
  
  const content = block.content.trim()
  return content.startsWith('<svg') && content.endsWith('</svg>')
}

const openPreview = (block) => {
  previewContent.value = block.content
  showPreviewModal.value = true
}

const closePreview = () => {
  showPreviewModal.value = false
}

const openSvgPreview = (block) => {
  svgContent.value = block.content
  showSvgPreviewModal.value = true
}

const closeSvgPreview = () => {
  showSvgPreviewModal.value = false
}

const openSvgInNewTab = () => {
  const html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>body { margin: 0; display: flex; justify-content: center; align-items: center; min-height: 100vh; background: #f5f5f5; }</style>
</head>
<body>${svgContent.value}</body>
</html>`
  const blob = new Blob([html], { type: 'text/html' })
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank')
}

const copyCode = (code) => {
  navigator.clipboard.writeText(code).then(() => {
    alert('代码已复制到剪贴板')
  })
}

const openInNewTab = () => {
  const blob = new Blob([previewContent.value], { type: 'text/html' })
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank')
}
</script>

<style scoped>
.message-text-content {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.6;
}

.text-block {
  white-space: pre-wrap;
}

.code-block {
  margin: 12px 0;
  border-radius: 8px;
  overflow: hidden;
  background: #1e293b;
}

.code-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #334155;
  border-bottom: 1px solid #475569;
}

.code-lang {
  font-size: 12px;
  color: #94a3b8;
  text-transform: uppercase;
}

.code-actions {
  display: flex;
  gap: 8px;
}

.preview-btn, .copy-btn {
  padding: 4px 10px;
  font-size: 12px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
}

.preview-btn {
  background: #8b5cf6;
  color: white;
}

.preview-btn:hover {
  background: #7c3aed;
}

.copy-btn {
  background: #475569;
  color: #e2e8f0;
}

.copy-btn:hover {
  background: #64748b;
}

.code-block pre {
  margin: 0;
  padding: 12px;
  overflow-x: auto;
}

.code-block code {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 13px;
  color: #e2e8f0;
  line-height: 1.5;
}

.preview-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.preview-modal {
  background: #1e293b;
  border-radius: 12px;
  width: 90%;
  max-width: 1200px;
  height: 85vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}

.preview-modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  background: #334155;
  border-radius: 12px 12px 0 0;
  border-bottom: 1px solid #475569;
}

.preview-modal-header h3 {
  margin: 0;
  color: #e2e8f0;
  font-size: 16px;
}

.preview-modal-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.open-new-btn {
  padding: 6px 14px;
  font-size: 13px;
  background: #0ea5e9;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
}

.open-new-btn:hover {
  background: #0284c7;
}

.close-btn {
  width: 32px;
  height: 32px;
  font-size: 24px;
  background: #475569;
  color: #e2e8f0;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.close-btn:hover {
  background: #ef4444;
}

.preview-modal-body {
  flex: 1;
  padding: 0;
  overflow: hidden;
  border-radius: 0 0 12px 12px;
}

.preview-iframe {
  width: 100%;
  height: 100%;
  border: none;
  background: white;
}

.svg-preview-body {
  display: flex;
  justify-content: center;
  align-items: center;
  background: #f5f5f5;
  min-height: 400px;
}

.svg-container {
  max-width: 100%;
  max-height: 70vh;
}

.svg-container svg {
  max-width: 100%;
  height: auto;
}
</style>
