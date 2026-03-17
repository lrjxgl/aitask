<template>
  <div class="skills-page container">
    <div class="page-header">
      <h2>技能管理</h2>
      <div class="header-actions">
        <button @click="refreshSkills" class="btn btn-secondary" :disabled="refreshing">
          {{ refreshing ? '刷新中...' : '🔄 刷新' }}
        </button>
        <button @click="showInstallModal = true" class="btn btn-primary">
          ➕ 安装技能
        </button>
      </div>
    </div>

    <div v-if="searching" class="search-section card">
      <h4>🔍 ClawHub 搜索</h4>
      <div class="search-row">
        <input
          v-model="searchQuery"
          type="text"
          class="input"
          placeholder="输入关键词搜索 ClawHub 技能..."
          @keydown.enter="searchClawhub"
        />
        <button @click="searchClawhub" class="btn btn-primary" :disabled="searching || !searchQuery">
          搜索
        </button>
      </div>
      <div v-if="searchResults" class="search-results">
        <pre>{{ searchResults }}</pre>
      </div>
    </div>

    <div class="skills-grid">
      <div
        v-for="skill in skills"
        :key="skill.name"
        class="skill-card card"
      >
        <div class="skill-header">
          <h3 class="skill-name">{{ skill.name }}</h3>
          <span class="skill-version">v{{ skill.version || '1.0.0' }}</span>
        </div>

        <div class="skill-description">
          {{ skill.description || '暂无描述' }}
        </div>

        <div class="skill-meta">
          <span v-if="skill.author" class="skill-author">作者: {{ skill.author }}</span>
        </div>

        <div class="skill-actions">
          <button
            v-if="skill.has_config"
            @click="openSkillSettings(skill.name)"
            class="btn btn-secondary btn-sm"
          >
            ⚙️ 设置
          </button>
          <button
            @click="uninstallSkill(skill.name)"
            class="btn btn-danger btn-sm"
            :disabled="uninstallingSkill === skill.name"
          >
            {{ uninstallingSkill === skill.name ? '卸载中...' : '🗑️ 卸载' }}
          </button>
        </div>
      </div>

      <div v-if="skills.length === 0" class="empty-state card">
        <div class="empty-icon">✨</div>
        <h3>暂无技能</h3>
        <p>点击"安装技能"从 ClawHub 安装或创建新技能</p>
      </div>
    </div>

    <div v-if="showInstallModal" class="modal-overlay" @click="showInstallModal = false">
      <div class="modal" @click.stop>
        <div class="modal-header">
          <h3>安装技能</h3>
          <button @click="showInstallModal = false" class="close-btn">×</button>
        </div>
        <div class="modal-body">
          <div class="form-group">
            <label>ClawHub URL 或技能名称</label>
            <input
              v-model="installUrl"
              type="text"
              class="input"
              placeholder="例如: sonoscli 或 https://clawhub.ai/skill/xxx"
            />
          </div>
          <div class="form-group">
            <label>或从 ClawHub 浏览安装</label>
            <button @click="browseClawhub" class="btn btn-secondary">
              🌐 浏览 ClawHub
            </button>
          </div>
        </div>
        <div class="modal-footer">
          <button @click="showInstallModal = false" class="btn btn-secondary">取消</button>
          <button @click="installSkill" class="btn btn-primary" :disabled="!installUrl || installing">
            {{ installing ? '安装中...' : '安装' }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="showSettingsModal" class="modal-overlay" @click="closeSettingsModal">
      <div class="modal" @click.stop>
        <div class="modal-header">
          <h3>技能设置 - {{ settingSkillName }}</h3>
          <button @click="closeSettingsModal" class="close-btn">×</button>
        </div>
        <div class="modal-body">
          <div v-if="loadingSettings" class="loading">加载中...</div>
          <div v-else-if="skillSettingsError" class="error-message">{{ skillSettingsError }}</div>
          <div v-else class="settings-form">
            <div v-for="(value, key) in skillSettings" :key="key" class="form-group">
              <label :for="key">{{ key }}</label>
              <input
                v-if="typeof value === 'string'"
                :id="key"
                v-model="skillSettings[key]"
                type="text"
                class="form-control"
              />
              <input
                v-else-if="typeof value === 'number'"
                :id="key"
                v-model="skillSettings[key]"
                type="number"
                class="form-control"
              />
              <select
                v-else-if="typeof value === 'boolean'"
                :id="key"
                v-model="skillSettings[key]"
                class="form-control"
              >
                <option :value="true">是</option>
                <option :value="false">否</option>
              </select>
              <textarea
                v-else-if="typeof value === 'object'"
                :id="key"
                v-model="skillSettings[key]"
                class="form-control"
                rows="3"
              ></textarea>
              <input
                v-else
                :id="key"
                v-model="skillSettings[key]"
                type="text"
                class="form-control"
              />
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button @click="closeSettingsModal" class="btn btn-secondary">取消</button>
          <button 
            @click="saveSkillSettings" 
            class="btn btn-primary"
            :disabled="savingSettings"
          >
            {{ savingSettings ? '保存中...' : '保存' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { skillsAPI } from '../services/api'

const skills = ref([])
const refreshing = ref(false)
const searching = ref(false)
const searchQuery = ref('')
const searchResults = ref('')
const showInstallModal = ref(false)
const showSettingsModal = ref(false)
const settingSkillName = ref('')
const skillSettings = ref({})
const loadingSettings = ref(false)
const savingSettings = ref(false)
const skillSettingsError = ref('')
const installUrl = ref('')
const installing = ref(false)
const uninstallingSkill = ref('')

const loadSkills = async () => {
  try {
    const res = await skillsAPI.getSkills()
    skills.value = res.skills || []
  } catch (error) {
    console.error('加载技能失败:', error)
  }
}

const refreshSkills = async () => {
  refreshing.value = true
  await loadSkills()
  refreshing.value = false
}

const searchClawhub = async () => {
  if (!searchQuery.value) return
  searching.value = true
  searchResults.value = ''
  try {
    const res = await skillsAPI.searchSkills(searchQuery.value)
    searchResults.value = res.results || res.error || '无结果'
  } catch (error) {
    searchResults.value = '搜索失败: ' + error.message
  }
  searching.value = false
}

const installSkill = async () => {
  if (!installUrl.value) return
  installing.value = true
  try {
    const res = await skillsAPI.installSkill(installUrl.value)
    if (res.success) {
      alert('安装成功!')
      showInstallModal.value = false
      installUrl.value = ''
      await loadSkills()
    } else {
      alert('安装失败: ' + (res.error || '未知错误'))
    }
  } catch (error) {
    alert('安装失败: ' + error.message)
  }
  installing.value = false
}

const uninstallSkill = async (name) => {
  if (!confirm(`确定要卸载技能 "${name}" 吗?`)) return
  uninstallingSkill.value = name
  try {
    const res = await skillsAPI.uninstallSkill(name)
    if (res.success) {
      alert('卸载成功!')
      await loadSkills()
    } else {
      alert('卸载失败: ' + (res.error || '未知错误'))
    }
  } catch (error) {
    alert('卸载失败: ' + error.message)
  }
  uninstallingSkill.value = ''
}

const testSkill = (name) => {
  window.location.href = `/?session_id=new&skill=${name}`
}

const openSkillSettings = async (name) => {
  settingSkillName.value = name
  loadingSettings.value = true
  skillSettingsError.value = ''
  showSettingsModal.value = true
  
  try {
    const res = await fetch(`${import.meta.env.VITE_API_BASE || ''}/api/skills/${name}/config`)
    const data = await res.json()
    if (data.success) {
      skillSettings.value = data.config || {}
    } else {
      skillSettingsError.value = data.detail || '无法加载配置'
    }
  } catch (error) {
    skillSettingsError.value = '加载配置失败: ' + error.message
  } finally {
    loadingSettings.value = false
  }
}

const saveSkillSettings = async () => {
  savingSettings.value = true
  try {
    const res = await fetch(`${import.meta.env.VITE_API_BASE || ''}/api/skills/${settingSkillName.value}/config`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(skillSettings.value)
    })
    const data = await res.json()
    if (data.success) {
      closeSettingsModal()
    } else {
      alert('保存失败: ' + (data.detail || '未知错误'))
    }
  } catch (error) {
    alert('保存失败: ' + error.message)
  } finally {
    savingSettings.value = false
  }
}

const closeSettingsModal = () => {
  showSettingsModal.value = false
  settingSkillName.value = ''
  skillSettings.value = {}
}

const browseClawhub = () => {
  window.open('https://clawhub.ai/', '_blank')
}

onMounted(() => {
  loadSkills()
})
</script>

<style scoped>
.skills-page {
  padding: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.skills-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

.skill-card {
  padding: 16px;
}

.skill-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.skill-name {
  margin: 0;
  font-size: 18px;
}

.skill-version {
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-color);
  padding: 2px 8px;
  border-radius: 4px;
}

.skill-description {
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.skill-meta {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.skill-actions {
  display: flex;
  gap: 8px;
}

.search-section {
  margin-bottom: 24px;
  padding: 16px;
}

.search-row {
  display: flex;
  gap: 12px;
  margin-top: 12px;
}

.search-row .input {
  flex: 1;
}

.search-results {
  margin-top: 12px;
  padding: 12px;
  background: var(--bg-color);
  border-radius: 6px;
  max-height: 300px;
  overflow: auto;
}

.search-results pre {
  margin: 0;
  white-space: pre-wrap;
  font-size: 12px;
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
  background: var(--bg-color);
  border-radius: 12px;
  width: 90%;
  max-width: 500px;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  border-bottom: 1px solid var(--border-color);
}

.modal-header h3 {
  margin: 0;
}

.close-btn {
  background: none;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: var(--text-secondary);
}

.modal-body {
  padding: 16px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  font-weight: 500;
}

.form-group .input,
.form-group .form-control {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
}

.form-group textarea.form-control {
  resize: vertical;
  font-family: inherit;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px;
  border-top: 1px solid var(--border-color);
}

.loading {
  text-align: center;
  padding: 20px;
  color: var(--text-secondary);
}

.error-message {
  color: #dc3545;
  padding: 12px;
  background: #f8d7da;
  border-radius: 4px;
  margin-bottom: 12px;
}

.settings-form {
  max-height: 60vh;
  overflow-y: auto;
}
</style>
