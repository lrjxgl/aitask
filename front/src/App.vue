<template>
  <div id="app">
    <header class="app-header">
      <div class="header-content">
        <h1 class="logo">
          <span class="logo-icon">🤖</span>
          老雷AI万能助手
        </h1>
        <nav class="nav">
          <router-link to="/" class="nav-link">任务</router-link>
          <router-link to="/skills" class="nav-link">技能</router-link>
          <router-link to="/tools" class="nav-link">工具</router-link>
          <router-link to="/commands" class="nav-link">命令</router-link>
          <router-link to="/apps" class="nav-link">应用</router-link>
          <router-link to="/sessions" class="nav-link">历史</router-link>
        </nav>
      </div>
    </header>
    <main class="app-main">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useAgentStore } from './stores/agent'

const agentStore = useAgentStore()

onMounted(async () => {
  await agentStore.loadTools()
})
</script>

<style scoped>
.app-header {
  background: white;
  border-bottom: 1px solid var(--border-color);
  position: sticky;
  top: 0;
  z-index: 100;
}

.header-content {
  max-width: 1400px;
  margin: 0 auto;
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.logo {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.logo-icon {
  font-size: 28px;
}

.nav {
  display: flex;
  gap: 8px;
}

.nav-link {
  padding: 8px 16px;
  border-radius: 8px;
  text-decoration: none;
  color: var(--text-secondary);
  font-weight: 500;
  transition: all 0.2s;
}

.nav-link:hover {
  background: var(--bg-color);
  color: var(--text-primary);
}

.nav-link.router-link-active {
  background: var(--primary-color);
  color: white;
}

.app-main {
  min-height: calc(100vh - 73px);
}
</style>
