import { reactive } from 'vue'
import { api, getToken, setToken } from './api'

export const store = reactive({
  user: null,
  token: getToken(),
  aiStatus: { enabled: false, model: 'deepseek-chat' },
  toast: { text: '', type: 'info', visible: false },

  notify(text, type = 'info') {
    this.toast = { text, type, visible: true }
    window.clearTimeout(this._timer)
    this._timer = window.setTimeout(() => {
      this.toast.visible = false
    }, 3200)
  },

  setAuth(payload) {
    this.token = payload.token
    this.user = payload.user
    setToken(payload.token)
  },

  async restore() {
    if (!this.token) return
    try {
      this.user = await api.get('/api/auth/me')
    } catch (err) {
      this.logout(false)
    }
  },

  logout(notify = true) {
    this.token = ''
    this.user = null
    setToken('')
    if (notify) this.notify('已退出登录', 'info')
  },

  async loadAiStatus() {
    try {
      this.aiStatus = await api.get('/api/ai/status')
    } catch (err) {
      this.aiStatus = { enabled: false, model: 'deepseek-chat' }
    }
  }
})
