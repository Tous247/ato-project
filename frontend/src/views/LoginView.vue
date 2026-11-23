<template>
  <div class="auth-wrap">
    <div class="auth-card card">
      <h1>学卡 AI</h1>
      <p class="muted" style="text-align: center">
        粘贴笔记 → AI 生成问答卡片 → SM-2 间隔重复排期，把时间花在最该复习的卡片上。
      </p>

      <div class="tabs">
        <button :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
        <button :class="{ active: mode === 'register' }" @click="switchMode('register')">注册</button>
      </div>

      <form @submit.prevent="submit">
        <label class="field">
          <span>用户名</span>
          <input v-model.trim="form.username" class="input" placeholder="2-32 个字符" autocomplete="username" />
        </label>
        <label class="field">
          <span>密码</span>
          <input
            v-model="form.password"
            type="password"
            class="input"
            placeholder="至少 6 位"
            :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
          />
        </label>

        <p v-if="error" class="error">{{ error }}</p>

        <button class="btn btn-primary btn-block" :disabled="loading">
          {{ loading ? '处理中…' : mode === 'login' ? '登录' : '注册并登录' }}
        </button>
      </form>

      <p class="hint" style="text-align: center; margin-top: 14px">
        首次使用请先注册；数据保存在本机 SQLite，不会上传。
      </p>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { store } from '../store'

const router = useRouter()
const mode = ref('login')
const loading = ref(false)
const error = ref('')
const form = reactive({ username: '', password: '' })

function switchMode(next) {
  mode.value = next
  error.value = ''
}

async function submit() {
  error.value = ''
  if (!form.username) {
    error.value = '用户名为必填项'
    return
  }
  if (!form.password) {
    error.value = '密码为必填项'
    return
  }
  if (mode.value === 'register' && form.password.length < 6) {
    error.value = '密码长度至少 6 位'
    return
  }

  loading.value = true
  try {
    const path = mode.value === 'login' ? '/api/auth/login' : '/api/auth/register'
    const payload = await api.post(path, { username: form.username, password: form.password })
    store.setAuth(payload)
    store.notify(mode.value === 'login' ? '登录成功' : '注册成功，已自动登录', 'success')
    router.push('/decks')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
