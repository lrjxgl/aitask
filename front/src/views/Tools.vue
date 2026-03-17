<template>
  <div class="tools-page container">
    <div class="page-header">
      <h2>工具管理</h2>
      <div class="header-actions">
        <button @click="showCreateModal" class="btn btn-primary">
          ➕ 创建工具
        </button>
        <button @click="refreshTools" class="btn btn-secondary" :disabled="refreshing">
          {{ refreshing ? '刷新中...' : '🔄 刷新' }}
        </button>
      </div>
    </div>

    <div class="tools-grid">
      <div
        v-for="tool in tools"
        :key="tool.name"
        class="tool-card card"
        :class="{ 'tool-available': tool.available === true, 'tool-unavailable': tool.available !== true }"
      >
        <div class="tool-header">
          <h3 class="tool-name">{{ tool.name }}</h3>
          <span class="tool-status" :class="tool.available === true ? 'status-available' : 'status-unavailable'">
            {{ tool.available === true ? '✓ 可用' : '✗ 不可用' }}
          </span>
        </div>

        <div class="tool-description">
          {{ tool.description || '暂无描述' }}
        </div>

        <div class="tool-actions">
          <button
            @click="toggleConfig(tool.name)"
            class="btn btn-secondary btn-sm"
          >
            ⚙️ 配置
          </button>
          <button
            @click="deleteTool(tool.name)"
            class="btn btn-danger btn-sm"
            :disabled="deletingTool === tool.name"
          >
            {{ deletingTool === tool.name ? '删除中...' : '🗑️ 删除' }}
          </button>
        </div>

        <div v-if="tool.parameters && Object.keys(tool.parameters).length > 0" class="tool-params">
          <h4>参数</h4>
          <div
            v-for="(param, key) in tool.parameters"
            :key="key"
            class="param-item"
          >
            <span class="param-name">{{ key }}</span>
            <span class="param-type">{{ param.type }}</span>
            <span v-if="param.required" class="badge badge-warning">必填</span>
            <span v-if="param.default" class="param-default">默认: {{ param.default }}</span>
          </div>
        </div>

        <div v-if="expandedTool === tool.name" class="tool-config">
          <h4>工具配置</h4>
          <div
            v-for="(value, key) in tool.config"
            :key="key"
            class="config-item"
          >
            <label>{{ key }}</label>
            <input
              v-model="toolConfigs[tool.name][key]"
              type="text"
              class="input"
            />
          </div>
          <div class="config-actions">
            <button
              @click="saveConfig(tool.name)"
              class="btn btn-primary"
              :disabled="savingTool === tool.name"
            >
              {{ savingTool === tool.name ? '保存中...' : '保存配置' }}
            </button>
          </div>
        </div>
      </div>

      <div v-if="tools.length === 0" class="empty-state card">
        <div class="empty-icon">🔧</div>
        <h3>暂无工具</h3>
        <p>老雷AI万能助手会在需要时自动创建工具</p>
      </div>
    </div>

    <!-- 创建工具弹框 -->
    <div v-if="createModalVisible" class="modal-overlay" @click.self="closeCreateModal">
      <div class="modal-content">
        <div class="modal-header">
          <h3>创建新工具</h3>
          <button @click="closeCreateModal" class="btn-close">×</button>
        </div>
        <div class="modal-body">
          <div class="form-group">
            <label>工具需求描述</label>
            <textarea
              v-model="createToolDescription"
              class="input textarea"
              placeholder="描述你想要创建的工具功能，例如：创建一个可以计算MD5哈希值的工具"
              rows="6"
            ></textarea>
            <p class="form-hint">详细描述工具的功能、输入参数和预期输出</p>
          </div>
        </div>
        <div class="modal-footer">
          <button @click="closeCreateModal" class="btn btn-secondary">取消</button>
          <button
            @click="createTool"
            class="btn btn-primary"
            :disabled="creatingTool || !createToolDescription.trim()"
          >
            {{ creatingTool ? '创建中...' : '创建工具' }}
          </button>
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, onMounted, reactive } from 'vue'
import { toolsAPI } from '../services/api'

const tools = ref([])
const expandedTool = ref(null)
const toolConfigs = reactive({})
const savingTool = ref(null)
const deletingTool = ref(null)
const refreshing = ref(false)

// 创建工具相关
const createModalVisible = ref(false)
const createToolDescription = ref('')
const creatingTool = ref(false)

const showCreateModal = () => {
  createModalVisible.value = true
  createToolDescription.value = ''
}

const closeCreateModal = () => {
  createModalVisible.value = false
  createToolDescription.value = ''
}

const createTool = async () => {
  if (!createToolDescription.value.trim()) {
    alert('请输入工具需求描述')
    return
  }
  
  creatingTool.value = true
  try {
    const result = await toolsAPI.create(createToolDescription.value)
    if (result.success) {
      alert('工具创建任务已提交，后台正在异步创建中...')
      closeCreateModal()
      // 刷新工具列表
      await loadTools()
    } else {
      alert('创建失败: ' + (result.error || '未知错误'))
    }
  } catch (error) {
    console.error('Failed to create tool:', error)
    alert('创建失败: ' + error.message)
  } finally {
    creatingTool.value = false
  }
}

const loadTools = async () => {
  try {
    const result = await toolsAPI.getAll()
    tools.value = result.tools
    
    tools.value.forEach(tool => {
      toolConfigs[tool.name] = { ...tool.config }
    })
  } catch (error) {
    console.error('Failed to load tools:', error)
  }
}



const refreshTools = async () => {
  refreshing.value = true
  try {
    const result = await toolsAPI.refresh()
    tools.value = result.tools
    alert(result.message)
  } catch (error) {
    console.error('Failed to refresh tools:', error)
    alert('刷新失败')
  } finally {
    refreshing.value = false
  }
}

const toggleConfig = (toolName) => {
  expandedTool.value = expandedTool.value === toolName ? null : toolName
}

const saveConfig = async (toolName) => {
  savingTool.value = toolName
  try {
    await toolsAPI.updateConfig(toolName, toolConfigs[toolName])
    alert('配置保存成功')
  } catch (error) {
    console.error('Failed to save config:', error)
    alert('配置保存失败')
  } finally {
    savingTool.value = null
  }
}

const deleteTool = async (toolName) => {
  if (!confirm(`确定要删除工具 "${toolName}" 吗？此操作不可恢复。`)) {
    return
  }
  
  deletingTool.value = toolName
  try {
    await toolsAPI.delete(toolName)
    tools.value = tools.value.filter(t => t.name !== toolName)
    alert('工具已删除')
  } catch (error) {
    console.error('Failed to delete tool:', error)
    alert('删除失败')
  } finally {
    deletingTool.value = null
  }
}

onMounted(async () => {
  await loadTools()
})
</script>

<style scoped>
.tools-page {
  padding-bottom: 40px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-header h2 {
  font-size: 24px;
  font-weight: 700;
}

.tools-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 20px;
  margin-bottom: 24px;
}

.tool-card {
  padding: 20px;
}

.tool-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.tool-name {
  font-size: 18px;
  font-weight: 600;
}

.tool-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 12px;
}

.tool-description {
  color: var(--text-secondary);
  margin-bottom: 16px;
  line-height: 1.5;
}

.tool-params {
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
}

.tool-params h4 {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 8px;
}

.param-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  background: var(--bg-color);
  border-radius: 6px;
  margin-bottom: 6px;
  font-size: 13px;
}

.param-name {
  font-weight: 600;
  font-family: monospace;
}

.param-type {
  color: var(--primary-color);
  font-size: 12px;
}

.param-default {
  color: var(--text-secondary);
  font-size: 12px;
  margin-left: auto;
}

.tool-config {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border-color);
}

.tool-config h4 {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.config-item {
  margin-bottom: 12px;
}

.config-item label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 4px;
}

.config-actions {
  margin-top: 16px;
}

.empty-state {
  grid-column: 1 / -1;
  text-align: center;
  padding: 60px 20px;
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tag {
  padding: 6px 12px;
  background: var(--bg-color);
  border-radius: 6px;
  font-size: 13px;
  font-family: monospace;
}

.tag.more {
  background: var(--primary-color);
  color: white;
}

/* 创建工具弹框样式 */
.header-actions {
  display: flex;
  gap: 12px;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: var(--card-bg);
  border-radius: 12px;
  width: 90%;
  max-width: 500px;
  max-height: 90vh;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 24px;
  border-bottom: 1px solid var(--border-color);
}

.modal-header h3 {
  font-size: 18px;
  font-weight: 600;
}

.btn-close {
  background: none;
  border: none;
  font-size: 24px;
  color: var(--text-secondary);
  cursor: pointer;
  padding: 0;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
}

.btn-close:hover {
  background: var(--bg-color);
  color: var(--text-primary);
}

.modal-body {
  padding: 24px;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-color);
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  font-weight: 500;
  margin-bottom: 8px;
  color: var(--text-primary);
}

.form-group .textarea {
  width: 100%;
  min-height: 120px;
  resize: vertical;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.5;
}

.form-group .textarea:focus {
  outline: none;
  border-color: var(--primary-color);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.form-hint {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 6px;
}
</style>
