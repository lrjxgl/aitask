<template>
  <div class="apps-page">
    <div class="page-header">
      <div class="header-left">
        <h2>我的应用</h2>
        <p class="subtitle">管理您创建的应用</p>
      </div>
      <button class="btn btn-primary btn-create" @click="showCreateModal = true">
        <span class="icon">+</span> 创建应用
      </button>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    
    <div v-else-if="apps.length === 0" class="empty-state">
      <div class="empty-icon">📱</div>
      <p>暂无应用</p>
      <p class="hint">在对话中描述您想要的应用，AI 会为您创建</p>
    </div>

    <div v-else class="apps-grid">
      <div v-for="app in apps" :key="app.app_id" class="app-card">
        <div class="app-header">
          <span class="app-type" :class="app.app_type">{{ app.app_type }}</span>
          <div class="app-actions">
            <button class="btn-icon" @click="viewApp(app)" title="查看应用">👁️</button>
            <button class="btn-icon" @click="editApp(app)" title="编辑/优化">✏️</button>
            <button class="btn-icon btn-danger" @click="confirmDelete(app)" title="删除">🗑️</button>
          </div>
        </div>
        <h3 class="app-name">{{ app.app_name }}</h3>
        <p class="app-desc">{{ app.description || '暂无描述' }}</p>
        <div class="app-meta">
          <span class="app-date">{{ formatDate(app.created_at) }}</span>
          <span class="app-files">{{ app.files?.length || 0 }} 个文件</span>
          <span v-if="app.version" class="app-version">v{{ app.version }}</span>
        </div>
        <div v-if="optimizationStatus[app.app_id]" class="optimization-status" :class="optimizationStatus[app.app_id].status">
          <span class="status-icon">
            {{ optimizationStatus[app.app_id].status === 'optimizing' ? '⏳' :
               optimizationStatus[app.app_id].status === 'completed' ? '✅' : '❌' }}
          </span>
          <span class="status-text">{{ optimizationStatus[app.app_id].message }}</span>
        </div>
        <div v-if="creationStatus[app.app_id]" class="creation-status" :class="creationStatus[app.app_id].status">
          <span class="status-icon">
            {{ creationStatus[app.app_id].status === 'creating' || creationStatus[app.app_id].status === 'generating' || creationStatus[app.app_id].status === 'creating_files' ? '⏳' :
               creationStatus[app.app_id].status === 'completed' ? '✅' : '❌' }}
          </span>
          <span class="status-text">{{ creationStatus[app.app_id].message }}</span>
        </div>
      </div>
    </div>

    <div v-if="showDeleteModal" class="modal-overlay" @click="showDeleteModal = false">
      <div class="modal" @click.stop>
        <h3>确认删除</h3>
        <p>确定要删除应用 "{{ appToDelete?.app_name }}" 吗？</p>
        <p class="warning">此操作不可恢复！</p>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="showDeleteModal = false">取消</button>
          <button class="btn btn-danger" @click="deleteApp">确认删除</button>
        </div>
      </div>
    </div>

    <div v-if="showEditModal" class="modal-overlay" @click="showEditModal = false">
      <div class="modal modal-large" @click.stop>
        <h3>编辑应用: {{ appToEdit?.app_name }}</h3>

        <!-- 文件列表 -->
        <div class="file-section">
          <h4>应用文件</h4>
          <div class="file-list-inline">
            <span v-for="(file, index) in getCodeFiles(appToEdit)" :key="file.path" class="file-tag">
              {{ file.name }}<span v-if="index < getCodeFiles(appToEdit).length - 1">, </span>
            </span>
          </div>
        </div>

        <!-- 优化输入 -->
        <div class="optimize-section">
          <h4>优化应用</h4>
          <p class="hint">描述您想要的改进，AI 将基于现有应用进行优化</p>
          <textarea
            v-model="optimizeFeedback"
            class="optimize-textarea"
            placeholder="例如：\n- 修改 index.html 的背景颜色为深蓝色\n- 在 app.js 中添加搜索功能\n- 优化 style.css 的移动端样式"
            rows="4"
          ></textarea>
        </div>

        <div class="modal-actions">
          <button class="btn btn-secondary" @click="showEditModal = false">关闭</button>
          <button class="btn btn-primary" @click="submitOptimizeFromEdit" :disabled="optimizing || !optimizeFeedback.trim()">
            {{ optimizing ? '优化中...' : '开始优化' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 创建应用弹框 -->
    <div v-if="showCreateModal" class="modal-overlay" @click="showCreateModal = false">
      <div class="modal modal-large" @click.stop>
        <h3>创建新应用</h3>
        <p class="hint">描述您想要的应用，AI 将为您生成 HTML5 应用</p>
        <textarea
          v-model="createAppDescription"
          class="optimize-textarea"
          placeholder="例如：\n- 创建一个待办事项应用，可以添加、删除、标记完成任务\n- 创建一个计算器应用，支持加减乘除运算\n- 创建一个天气预报应用，显示当前城市温度和天气图标"
          rows="6"
        ></textarea>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="showCreateModal = false" :disabled="creating">取消</button>
          <button class="btn btn-primary" @click="submitCreateApp" :disabled="creating || !createAppDescription.trim()">
            {{ creating ? '创建中...' : '开始创建' }}
          </button>
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const loading = ref(true)
const apps = ref([])
const showDeleteModal = ref(false)
const showEditModal = ref(false)
const showCreateModal = ref(false)
const appToDelete = ref(null)
const appToEdit = ref(null)
const optimizeFeedback = ref('')
const optimizing = ref(false)
const optimizationStatus = ref({})
const createAppDescription = ref('')
const creating = ref(false)
const creationStatus = ref({})
let statusCheckInterval = null
let creationCheckInterval = null

const API_BASE = import.meta.env.VITE_SERVER_URL || 'http://localhost:8000'

async function loadApps() {
  loading.value = true
  try {
    const res = await fetch(`${API_BASE}/api/apps`)
    const data = await res.json()
    apps.value = data.apps || []
  } catch (e) {
    console.error('Failed to load apps:', e)
  }
  loading.value = false
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN', { 
    year: 'numeric', 
    month: '2-digit', 
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

function viewApp(app) {
  // 新窗口打开应用地址
  const appUrl = `${API_BASE}/apps/${app.app_id}/index.html`
  window.open(appUrl, '_blank')
}

function getCodeFiles(app) {
  if (!app || !app.files) return []
  return app.files.filter(file => {
    const name = typeof file === 'string' ? file : (file.name || '')
    return name.endsWith('.html') || name.endsWith('.css') || name.endsWith('.js')
  }).map(file => {
    // 统一转换为对象格式，包含 name 和 path
    const name = typeof file === 'string' ? file : (file.name || '')
    return {
      name: name,
      path: typeof file === 'string' ? `${API_BASE}/apps/${app.app_id}/${name}` : (file.path || '')
    }
  })
}

async function submitOptimizeFromEdit() {
  if (!appToEdit.value || !optimizeFeedback.value.trim()) return

  optimizing.value = true
  const appId = appToEdit.value.app_id

  try {
    const res = await fetch(`${API_BASE}/api/apps/${appId}/optimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ feedback: optimizeFeedback.value })
    })
    const data = await res.json()

    if (data.success) {
      // 关闭对话框，开始轮询状态
      showEditModal.value = false
      optimizeFeedback.value = ''

      // 初始化状态
      optimizationStatus.value[appId] = {
        status: 'optimizing',
        message: '正在优化...'
      }

      // 开始轮询状态
      startStatusCheck(appId)
    } else {
      alert(data.message || '提交失败')
    }
  } catch (e) {
    alert(`提交失败: ${e.message}`)
  }
  optimizing.value = false
}

function startStatusCheck(appId) {
  // 清除之前的轮询
  if (statusCheckInterval) {
    clearInterval(statusCheckInterval)
  }

  // 每2秒检查一次状态
  statusCheckInterval = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/apps/${appId}/optimize/status`)
      const data = await res.json()

      if (data.success) {
        optimizationStatus.value[appId] = data.status

        // 如果优化完成或失败，停止轮询
        if (data.status.status === 'completed' || data.status.status === 'failed') {
          clearInterval(statusCheckInterval)
          statusCheckInterval = null

          if (data.status.status === 'completed') {
            loadApps()
            alert('应用优化完成！')
          } else {
            alert(`优化失败: ${data.status.message}`)
          }
        }
      }
    } catch (e) {
      console.error('检查优化状态失败:', e)
    }
  }, 2000)
}

function editApp(app) {
  appToEdit.value = app
  optimizeFeedback.value = ''
  showEditModal.value = true
}

function openFile(file) {
  const url = `${API_BASE}/api/file?path=${encodeURIComponent(file.path)}`
  window.open(url, '_blank')
}

async function submitCreateApp() {
  if (!createAppDescription.value.trim()) return

  creating.value = true

  try {
    // 调用后端 API 创建应用
    const res = await fetch(`${API_BASE}/api/apps/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ description: createAppDescription.value })
    })
    const data = await res.json()

    if (data.success) {
      showCreateModal.value = false
      createAppDescription.value = ''

      // 初始化创建状态
      const appId = data.app_id
      creationStatus.value[appId] = {
        status: 'creating',
        message: '开始创建应用...'
      }

      // 刷新应用列表显示创建中的应用
      loadApps()

      // 开始轮询创建状态
      startCreationStatusCheck(appId)
    } else {
      alert(data.message || '创建失败')
    }
  } catch (e) {
    alert(`创建失败: ${e.message}`)
  }
  creating.value = false
}

function startCreationStatusCheck(appId) {
  // 清除之前的轮询
  if (creationCheckInterval) {
    clearInterval(creationCheckInterval)
  }

  // 每2秒检查一次状态
  creationCheckInterval = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/apps/${appId}/create/status`)
      const data = await res.json()

      if (data.success) {
        creationStatus.value[appId] = data.status

        // 如果创建完成或失败，停止轮询
        if (data.status.status === 'completed' || data.status.status === 'failed') {
          clearInterval(creationCheckInterval)
          creationCheckInterval = null

          if (data.status.status === 'completed') {
            loadApps()
            alert('应用创建完成！')
          } else {
            alert(`创建失败: ${data.status.message}`)
          }
        }
      }
    } catch (e) {
      console.error('检查创建状态失败:', e)
    }
  }, 2000)
}

function confirmDelete(app) {
  appToDelete.value = app
  showDeleteModal.value = true
}

async function deleteApp() {
  if (!appToDelete.value) return
  
  try {
    const res = await fetch(`${API_BASE}/api/apps/${appToDelete.value.app_id}`, {
      method: 'DELETE'
    })
    const data = await res.json()
    if (data.success) {
      showDeleteModal.value = false
      appToDelete.value = null
      loadApps()
    } else {
      alert('删除失败')
    }
  } catch (e) {
    alert(`删除失败: ${e.message}`)
  }
}

onMounted(() => {
  loadApps()
})
</script>

<style scoped>
.apps-page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.header-left h2 {
  font-size: 24px;
  margin-bottom: 4px;
}

.btn-create {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px;
  font-size: 14px;
}

.btn-create .icon {
  font-size: 18px;
  font-weight: bold;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  font-size: 24px;
  margin-bottom: 8px;
}

.subtitle {
  color: var(--text-secondary);
}

.loading {
  text-align: center;
  padding: 40px;
  color: var(--text-secondary);
}

.empty-state {
  text-align: center;
  padding: 60px;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.hint {
  font-size: 14px;
  margin-top: 8px;
}

.apps-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.app-card {
  background: white;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 20px;
}

.app-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.app-type {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
  text-transform: uppercase;
}

.app-type.web { background: #e3f2fd; color: #1976d2; }
.app-type.gui { background: #f3e5f5; color: #7b1fa2; }
.app-type.cli { background: #e8f5e9; color: #388e3c; }
.app-type.data { background: #fff3e0; color: #f57c00; }

.app-actions {
  display: flex;
  gap: 8px;
}

.btn-icon {
  padding: 4px 8px;
  border: none;
  background: var(--bg-color);
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.btn-icon:hover {
  background: var(--border-color);
}

.btn-danger {
  color: #f44336;
}

.app-name {
  font-size: 18px;
  margin-bottom: 8px;
}

.app-desc {
  color: var(--text-secondary);
  font-size: 14px;
  margin-bottom: 12px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.app-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.app-command {
  background: #f5f5f5;
  padding: 8px;
  border-radius: 4px;
  font-size: 12px;
}

.app-command code {
  font-family: monospace;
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

.modal {
  background: white;
  border-radius: 12px;
  padding: 24px;
  max-width: 400px;
  width: 90%;
}

.modal-large {
  max-width: 600px;
}

.modal h3 {
  margin-bottom: 16px;
}

.warning {
  color: #f44336;
  font-weight: 500;
}

.file-section {
  margin-bottom: 20px;
}

.file-section h4 {
  margin-bottom: 12px;
  font-size: 16px;
  color: var(--text-primary);
}

.file-list-inline {
  font-family: monospace;
  font-size: 14px;
  color: var(--text-secondary);
  padding: 8px 12px;
  background: #f5f5f5;
  border-radius: 6px;
  line-height: 1.6;
}

.file-tag {
  color: var(--text-primary);
}

.optimize-section {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-color);
}

.optimize-section h4 {
  margin-bottom: 8px;
  font-size: 16px;
  color: var(--text-primary);
}

.modal-actions {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  margin-top: 20px;
}

.btn {
  padding: 8px 16px;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-weight: 500;
}

.btn-secondary {
  background: var(--bg-color);
  color: var(--text-primary);
}

.btn-danger {
  background: #f44336;
  color: white;
}

.btn-primary {
  background: var(--primary-color);
  color: white;
}

.btn-primary:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.optimize-textarea {
  width: 100%;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-size: 14px;
  resize: vertical;
  font-family: inherit;
}

.optimize-textarea:focus {
  outline: none;
  border-color: var(--primary-color);
}

.app-version {
  background: #e3f2fd;
  color: #1976d2;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.optimization-status {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.optimization-status.optimizing {
  background: #fff3e0;
  color: #f57c00;
}

.optimization-status.completed {
  background: #e8f5e9;
  color: #388e3c;
}

.optimization-status.failed {
  background: #ffebee;
  color: #c62828;
}

.creation-status {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.creation-status.creating,
.creation-status.generating,
.creation-status.creating_files {
  background: #e3f2fd;
  color: #1976d2;
}

.creation-status.completed {
  background: #e8f5e9;
  color: #388e3c;
}

.creation-status.failed {
  background: #ffebee;
  color: #c62828;
}

.status-icon {
  font-size: 16px;
}
</style>
