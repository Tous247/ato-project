<template>
  <div>
    <header v-if="store.user" class="topbar">
      <div class="topbar-inner">
        <router-link to="/decks" class="brand">学卡 <span>AI</span></router-link>
        <nav class="nav">
          <router-link to="/decks">卡组</router-link>
          <router-link to="/review">复习</router-link>
          <router-link to="/stats">统计</router-link>
        </nav>
        <div class="topbar-right">
          <span
            class="ai-badge"
            :class="store.aiStatus.enabled ? 'on' : 'off'"
            :title="store.aiStatus.enabled ? '已配置 DeepSeek API Key' : '未配置 Key，生成时使用本地规则拆卡'"
          >
            {{ store.aiStatus.enabled ? 'DeepSeek 已连接' : '本地规则模式' }}
          </span>
          <span class="user">{{ store.user.username }}</span>
          <button class="btn btn-ghost btn-sm" @click="logout">退出</button>
        </div>
      </div>
    </header>

    <main class="container">
      <router-view />
    </main>

    <div v-if="store.toast.visible" class="toast" :class="store.toast.type">
      {{ store.toast.text }}
    </div>
  </div>
</template>

<script setup>
import { onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { store } from './store'
import { onUnauthorized } from './api'

const router = useRouter()

onMounted(async () => {
  onUnauthorized(() => {
    store.logout(false)
    router.push('/login')
  })
  await store.restore()
  if (store.user) store.loadAiStatus()
})

watch(
  () => store.token,
  (token) => {
    if (token) store.loadAiStatus()
  }
)

function logout() {
  store.logout()
  router.push('/login')
}
</script>
