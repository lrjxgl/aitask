import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_SERVER_URL+'/api' || 'http://localhost:8000/api',
  timeout: 300000
})

export const taskAPI = {
  start: async (task, files = [], sessionId = null) => {
    const response = await api.post('/task/start', {
      task,
      files,
      session_id: sessionId
    })
    return response.data
  },

  optimize: async (sessionId, feedback) => {
    const response = await api.post('/task/optimize', {
      session_id: sessionId,
      feedback
    })
    return response.data
  },

  pause: async (sessionId) => {
    const response = await api.post(`/task/pause/${sessionId}`)
    return response.data
  },

  resume: async (sessionId) => {
    const response = await api.post(`/task/resume/${sessionId}`)
    return response.data
  },

  cancel: async (sessionId) => {
    const response = await api.post(`/task/cancel/${sessionId}`)
    return response.data
  },

  getStatus: async (sessionId) => {
    const response = await api.get(`/task/status/${sessionId}`)
    return response.data
  }
}

export const toolsAPI = {
  getAll: async () => {
    const response = await api.get('/tools')
    return response.data
  },

  get: async (toolName) => {
    const response = await api.get(`/tools/${toolName}`)
    return response.data
  },

  updateConfig: async (toolName, config) => {
    const response = await api.post(`/tools/${toolName}/config`, {
      tool_name: toolName,
      config
    })
    return response.data
  },

  refresh: async () => {
    const response = await api.post('/tools/refresh')
    return response.data
  },

  delete: async (toolName) => {
    const response = await api.post(`/tools/${toolName}/delete`)
    return response.data
  },

  create: async (description) => {
    const response = await api.post('/tools/create', {
      description
    })
    return response.data
  }
}

export const fileAPI = {
  upload: async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    const response = await api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    })
    return response.data
  },

  getUrl: (filename) => {
    return `/api/files/${filename}`
  }
}

export const systemAPI = {
  getCommands: async () => {
    const response = await api.get('/system/commands')
    return response.data
  },

  getSoftware: async () => {
    const response = await api.get('/system/software')
    return response.data
  },

  getSessions: async () => {
    const response = await api.get('/sessions')
    return response.data
  }
}

export const commandsAPI = {
  getAll: async () => {
    const response = await api.get('/commands')
    return response.data
  },

  get: async (commandName) => {
    const response = await api.get(`/commands/${commandName}`)
    return response.data
  },

  saveAll: async (commands) => {
    const response = await api.post('/commands', { commands })
    return response.data
  },

  getEnvVars: async () => {
    const response = await api.get('/env-vars')
    return response.data
  },

  saveEnvVars: async (envVars) => {
    const response = await api.post('/env-vars', { env_vars: envVars })
    return response.data
  }
}

export const skillsAPI = {
  getSkills: async () => {
    const response = await api.get('/skills')
    return response.data
  },

  installSkill: async (url) => {
    const response = await api.post('/skills/install', { url })
    return response.data
  },

  uninstallSkill: async (name) => {
    const response = await api.post('/skills/uninstall', { name })
    return response.data
  },

  searchSkills: async (query) => {
    const response = await api.get('/skills/search', { params: { q: query } })
    return response.data
  }
}

export default api
