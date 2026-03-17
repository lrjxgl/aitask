import { defineStore } from 'pinia'
import { taskAPI, toolsAPI, fileAPI } from '../services/api'

export const useAgentStore = defineStore('agent', {
  state: () => ({
    currentSessionId: null,
    taskStatus: 'idle',
    messages: [],
    currentTask: null,
    tools: [],
    uploadedFiles: [],
    isLoading: false,
    error: null,
    progress: null
  }),

  actions: {
    setSessionId(sessionId) {
      this.currentSessionId = sessionId
    },
    
    setMessages(messages) {
      this.messages = messages.map(msg => ({
        ...msg,
        timestamp: msg.timestamp || new Date().toISOString()
      }))
    },
    
    setAttachedFiles(files) {
      this.uploadedFiles = files
    },
    
    clearMessages() {
      this.messages = []
      this.currentSessionId = null
    },
    async startTask(task) {
      this.isLoading = true
      this.error = null
      this.taskStatus = 'processing'
      
      this.messages.push({
        role: 'user',
        content: task,
        files: [...this.uploadedFiles],
        timestamp: new Date().toISOString()
      })

      try {
        const result = await taskAPI.start(task, this.uploadedFiles, this.currentSessionId)
        
        this.currentSessionId = result.session_id
        this.taskStatus = result.result.success ? 'completed' : 'failed'
        
        this.messages.push({
          role: 'assistant',
          content: result.result,
          timestamp: new Date().toISOString()
        })

        this.uploadedFiles = []
        return result
      } catch (error) {
        this.error = error.message
        this.taskStatus = 'error'
        throw error
      } finally {
        this.isLoading = false
      }
    },

    async optimizeTask(feedback) {
      if (!this.currentSessionId) return

      this.isLoading = true
      this.error = null
      this.taskStatus = 'processing'

      this.messages.push({
        role: 'user',
        content: `优化反馈：${feedback}`,
        timestamp: new Date().toISOString()
      })

      try {
        const result = await taskAPI.optimize(this.currentSessionId, feedback)
        
        this.taskStatus = result.result.success ? 'completed' : 'failed'
        
        this.messages.push({
          role: 'assistant',
          content: result.result,
          timestamp: new Date().toISOString()
        })

        return result
      } catch (error) {
        this.error = error.message
        this.taskStatus = 'error'
        throw error
      } finally {
        this.isLoading = false
      }
    },

    async pauseTask() {
      if (!this.currentSessionId) return
      
      try {
        await taskAPI.pause(this.currentSessionId)
        this.taskStatus = 'paused'
      } catch (error) {
        this.error = error.message
      }
    },

    async resumeTask() {
      if (!this.currentSessionId) return
      
      try {
        await taskAPI.resume(this.currentSessionId)
        this.taskStatus = 'processing'
      } catch (error) {
        this.error = error.message
      }
    },

    async cancelTask() {
      if (!this.currentSessionId) return
      
      try {
        await taskAPI.cancel(this.currentSessionId)
        this.taskStatus = 'cancelled'
        this.currentSessionId = null
      } catch (error) {
        this.error = error.message
      }
    },

    async loadTools() {
      try {
        const result = await toolsAPI.getAll()
        this.tools = result.tools
      } catch (error) {
        this.error = error.message
      }
    },

    async uploadFile(file) {
      try {
        const result = await fileAPI.upload(file)
        this.uploadedFiles.push({
          name: result.filename,
          path: result.path,
          size: result.size
        })
        return result
      } catch (error) {
        this.error = error.message
        throw error
      }
    },

    removeUploadedFile(index) {
      this.uploadedFiles.splice(index, 1)
    },

    setAttachedFiles(files) {
      this.uploadedFiles = files.map(f => ({
        name: f.name,
        path: f.path,
        size: f.size
      }))
    },

    clearMessages() {
      this.messages = []
      this.currentSessionId = null
      this.taskStatus = 'idle'
    },

    updateProgress(progress) {
      this.progress = progress
    }
  }
})
