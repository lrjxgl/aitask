<template>
  <div class="commands-page container">
    <div class="page-header">
      <h2>命令管理</h2>
      <p class="page-description">管理可使用的AI命令，每行一个命令</p>
    </div>

    <div class="commands-layout">
      <!-- 左侧：命令编辑 -->
      <div class="commands-editor card">
        <div class="editor-header">
          <h3>📝 编辑命令</h3>
          <button @click="saveCommands" class="btn btn-primary" :disabled="saving">
            {{ saving ? '保存中...' : '💾 保存命令' }}
          </button>
        </div>
        <div class="editor-body">
          <textarea
            v-model="commandsText"
            class="commands-textarea"
            placeholder="输入命令，每行一个...&#10;例如：&#10;ffmpeg -i input.mp4 output.mp4&#10;git status&#10;npm install"
            rows="20"
          ></textarea>
          <div class="editor-hint">
            <span>💡 提示：每行一个命令，保存后会自动解析为可用命令列表</span>
            <span class="command-count">当前共 {{ commandCount }} 个命令</span>
          </div>
        </div>
      </div>

      <!-- 右侧：环境变量管理 -->
      <div class="env-editor card">
        <div class="editor-header">
          <h3>🔧 环境变量</h3>
          <button @click="saveEnvVars" class="btn btn-primary" :disabled="savingEnv">
            {{ savingEnv ? '保存中...' : '💾 保存环境变量' }}
          </button>
        </div>
        <div class="editor-body">
          <textarea
            v-model="envVarsText"
            class="commands-textarea"
            placeholder="输入环境变量，每行一个...&#10;例如：&#10;PATH=/usr/local/bin:/usr/bin&#10;NODE_ENV=production&#10;API_KEY=your_api_key"
            rows="20"
          ></textarea>
          <div class="editor-hint">
            <span>💡 提示：每行一个环境变量，格式为 KEY=VALUE，保存到 clipath.cfg</span>
            <span class="command-count">当前共 {{ envVarCount }} 个变量</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { commandsAPI } from '../services/api.js'

const commandsText = ref('')
const commands = ref([])
const envVarsText = ref('')
const envVars = ref([])
const loading = ref(false)
const saving = ref(false)
const savingEnv = ref(false)

const commandCount = computed(() => {
  return commandsText.value
    .split('\n')
    .map(line => line.trim())
    .filter(line => line.length > 0)
    .length
})

const envVarCount = computed(() => {
  return envVarsText.value
    .split('\n')
    .map(line => line.trim())
    .filter(line => line.length > 0 && line.includes('='))
    .length
})

const loadCommands = async () => {
  loading.value = true
  try {
    const response = await commandsAPI.getAll()
    if (response.success) {
      commands.value = response.commands || []
      // 将命令数组转换为文本
      commandsText.value = commands.value.join('\n')
    }
  } catch (error) {
    console.error('加载命令失败:', error)
    alert('加载命令失败: ' + error.message)
  } finally {
    loading.value = false
  }
}

const saveCommands = async () => {
  saving.value = true
  try {
    // 解析文本为命令数组
    const newCommands = commandsText.value
      .split('\n')
      .map(line => line.trim())
      .filter(line => line.length > 0)

    const response = await commandsAPI.saveAll(newCommands)
    if (response.success) {
      commands.value = newCommands
      alert('保存成功！')
    } else {
      alert('保存失败: ' + (response.error || '未知错误'))
    }
  } catch (error) {
    console.error('保存命令失败:', error)
    alert('保存命令失败: ' + error.message)
  } finally {
    saving.value = false
  }
}

const refreshCommands = () => {
  loadCommands()
}

const loadEnvVars = async () => {
  try {
    const response = await commandsAPI.getEnvVars()
    if (response.success) {
      envVars.value = response.env_vars || []
      // 将环境变量数组转换为文本
      envVarsText.value = envVars.value.join('\n')
    }
  } catch (error) {
    console.error('加载环境变量失败:', error)
    alert('加载环境变量失败: ' + error.message)
  }
}

const saveEnvVars = async () => {
  savingEnv.value = true
  try {
    // 解析文本为环境变量数组
    const newEnvVars = envVarsText.value
      .split('\n')
      .map(line => line.trim())
      .filter(line => line.length > 0)

    const response = await commandsAPI.saveEnvVars(newEnvVars)
    if (response.success) {
      envVars.value = newEnvVars
      alert('环境变量保存成功！')
    } else {
      alert('保存失败: ' + (response.error || '未知错误'))
    }
  } catch (error) {
    console.error('保存环境变量失败:', error)
    alert('保存环境变量失败: ' + error.message)
  } finally {
    savingEnv.value = false
  }
}

onMounted(() => {
  loadCommands()
  loadEnvVars()
})
</script>

<style scoped>
.commands-page {
  padding: 24px;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: var(--text-primary);
}

.page-description {
  color: var(--text-secondary);
  margin: 0;
}

.commands-layout {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

@media (max-width: 1024px) {
  .commands-layout {
    grid-template-columns: 1fr;
  }
}

/* 左侧编辑器 */
.commands-editor,
.env-editor {
  display: flex;
  flex-direction: column;
}

.editor-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color);
}

.editor-header h3 {
  margin: 0;
  font-size: 16px;
  color: var(--text-primary);
}

.editor-body {
  padding: 20px;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.commands-textarea {
  width: 100%;
  flex: 1;
  min-height: 400px;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
  resize: vertical;
  background: var(--bg-color);
  color: var(--text-primary);
}

.commands-textarea:focus {
  outline: none;
  border-color: var(--primary-color);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.editor-hint {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.command-count {
  background: var(--primary-color);
  color: white;
  padding: 2px 8px;
  border-radius: 12px;
  font-weight: 500;
}

/* 右侧列表 */
.commands-list {
  display: flex;
  flex-direction: column;
}

.list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color);
}

.list-header h3 {
  margin: 0;
  font-size: 16px;
  color: var(--text-primary);
}

.list-body {
  flex: 1;
  padding: 16px;
  overflow-y: auto;
  max-height: 500px;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: var(--text-secondary);
}

.loading-spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--border-color);
  border-top-color: var(--primary-color);
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 12px;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.empty-hint {
  font-size: 12px;
  margin-top: 4px;
}

.commands-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.command-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px;
  background: var(--bg-color);
  border-radius: 8px;
  border: 1px solid var(--border-color);
}

.command-number {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--primary-color);
  color: white;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.command-content {
  flex: 1;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  color: var(--text-primary);
  word-break: break-all;
  line-height: 1.5;
}

/* 按钮样式 */
.btn {
  padding: 8px 16px;
  border-radius: 6px;
  border: none;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-primary {
  background: var(--primary-color);
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: var(--primary-hover);
}

.btn-secondary {
  background: var(--bg-color);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}

.btn-secondary:hover:not(:disabled) {
  background: var(--border-color);
}

.btn-sm {
  padding: 6px 12px;
  font-size: 12px;
}
</style>
