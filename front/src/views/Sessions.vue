<template>
  <div class="sessions-page container">
    <div class="page-header">
      <h2>历史会话</h2>
      <button @click="loadSessions" class="btn btn-secondary">
        🔄 刷新
      </button>
    </div>

    <div v-if="sessions.length === 0" class="empty-state card">
      <div class="empty-icon">📋</div>
      <h3>暂无历史会话</h3>
      <p>开始新任务后，会话将显示在这里</p>
    </div>

    <div v-else class="sessions-list">
      <div
        v-for="session in sessions"
        :key="session.session_id"
        class="session-card card"
        @click="viewSession(session)"
      >
        <div class="session-header">
          <span class="session-title">{{ session.title || '未命名会话' }}</span>
          <span :class="['badge', `badge-${getStatusBadge(session.status)}`]">
            {{ getStatusText(session.status) }}
          </span>
        </div>
        
        <div class="session-preview">
          {{ session.preview || '暂无内容' }}
        </div>

        <div class="session-meta">
          <span class="meta-item">
            📅 {{ formatDate(session.updated_at) }}
          </span>
          <span class="meta-item">
            💬 {{ session.message_count || 0 }} 条消息
          </span>
          <button class="btn-delete" @click.stop="deleteSession(session.session_id)" title="删除会话">
            🗑️
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { API_BASE } from '../config'

const router = useRouter()
const sessions = ref([])

const loadSessions = async () => {
  try {
    const res = await fetch(`${API_BASE}/api/sessions`)
    const data = await res.json()
    sessions.value = data.sessions || []
  } catch (error) {
    console.error('Failed to load sessions:', error)
  }
}

const viewSession = async (session) => {
  router.push({
    path: '/',
    query: { session_id: session.session_id }
  })
}

const deleteSession = async (sessionId) => {
  if (!confirm('确定要删除这个会话吗？')) return
  
  try {
    const res = await fetch(`${API_BASE}/api/session/${sessionId}`, {
      method: 'DELETE'
    })
    const data = await res.json()
    if (data.success) {
      sessions.value = sessions.value.filter(s => s.session_id !== sessionId)
    }
  } catch (error) {
    console.error('Failed to delete session:', error)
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

const getStatusText = (status) => {
  const statusMap = {
    idle: '空闲',
    processing: '处理中',
    paused: '已暂停',
    completed: '已完成',
    failed: '失败',
    error: '错误',
    cancelled: '已取消'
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

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.sessions-page {
  padding-bottom: 40px;
}

.btn-delete {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 4px;
  transition: background-color 0.2s;
}

.btn-delete:hover {
  background-color: rgba(255, 0, 0, 0.1);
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

.empty-state {
  text-align: center;
  padding: 60px 20px;
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.sessions-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 16px;
}

.session-card {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.session-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.session-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.session-title {
  font-size: 16px;
  font-weight: 600;
}

.session-preview {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 12px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.session-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>
