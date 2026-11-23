<template>
  <section>
    <div class="row-between">
      <div>
        <h1>复习</h1>
        <p class="muted">
          今日到期 {{ totalDue }} 张 · 本轮已完成 {{ reviewed.length }} 张
          <span v-if="deckId"> · 仅当前卡组</span>
        </p>
      </div>
      <div class="row">
        <button class="btn" @click="reload">重新加载队列</button>
        <router-link to="/stats" class="btn">查看统计</router-link>
      </div>
    </div>

    <div v-if="loading" class="card empty">正在加载待复习卡片…</div>

    <div v-else-if="finished" class="card">
      <h2>本轮复习完成 🎉</h2>
      <p class="muted">共复习 {{ reviewed.length }} 张，剩余今日待复习 {{ remainingDue }} 张。</p>
      <div class="grid cols-4" style="margin: 14px 0">
        <div v-for="item in qualitySummary" :key="item.quality" class="stat">
          <div class="value">{{ item.count }}</div>
          <div class="label">{{ item.label }}</div>
        </div>
      </div>
      <div class="row">
        <button class="btn btn-primary" @click="reload">再来一轮</button>
        <router-link to="/decks" class="btn">返回卡组</router-link>
      </div>
    </div>

    <div v-else-if="!current" class="card empty">
      今天没有到期卡片了。<br />
      <span class="muted">新卡片创建当天即可复习；其余按 SM-2 间隔到期后再出现。</span>
    </div>

    <div v-else class="card">
      <div class="row-between" style="margin-bottom: 10px">
        <span class="badge">进度 {{ index }} / {{ queue.length }}</span>
        <span class="muted">到期日 {{ current.due_date }} · 间隔 {{ current.interval_days }} 天 · EF {{ current.ef }}</span>
      </div>

      <div class="flashcard" @click="reveal">
        <div class="front-label">问题</div>
        <div class="content">{{ current.front }}</div>
        <div v-if="revealed" class="back">{{ current.back }}</div>
        <p v-else class="hint" style="margin-top: 18px">点击卡片或按空格显示答案</p>
      </div>

      <div v-if="!revealed" class="row" style="margin-top: 14px">
        <button class="btn btn-primary btn-block" @click="reveal">显示答案</button>
      </div>
      <div v-else class="quality-buttons">
        <button class="btn btn-danger" :disabled="answering" @click="answer(0)">忘记 (1)</button>
        <button class="btn" :disabled="answering" @click="answer(3)">模糊 (2)</button>
        <button class="btn" :disabled="answering" @click="answer(4)">记得 (3)</button>
        <button class="btn btn-primary" :disabled="answering" @click="answer(5)">简单 (4)</button>
      </div>
      <p class="hint" style="margin-top: 10px">
        评价会立刻写入数据库：档位决定下次间隔（1 天 / 6 天 / 上次间隔 × 难易因子，EF 最低 1.3）。
      </p>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { store } from '../store'

const route = useRoute()
const deckId = ref(route.query.deck ? Number(route.query.deck) : null)

const queue = ref([])
const index = ref(0)
const revealed = ref(false)
const finished = ref(false)
const loading = ref(false)
const answering = ref(false)
const totalDue = ref(0)
const remainingDue = ref(0)
const reviewed = ref([])

const current = computed(() => queue.value[index.value] || null)

const qualitySummary = computed(() => {
  const labels = { 0: '忘记', 3: '模糊', 4: '记得', 5: '简单' }
  return Object.keys(labels).map((quality) => ({
    quality: Number(quality),
    label: labels[quality],
    count: reviewed.value.filter((item) => item.quality === Number(quality)).length
  }))
})

function reveal() {
  if (current.value) revealed.value = true
}

async function load() {
  loading.value = true
  finished.value = false
  index.value = 0
  revealed.value = false
  reviewed.value = []
  try {
    const query = deckId.value ? `?deck_id=${deckId.value}&limit=50` : '?limit=50'
    const data = await api.get(`/api/review/queue${query}`)
    queue.value = data.cards
    totalDue.value = data.total_due
    remainingDue.value = data.total_due
  } catch (err) {
    store.notify(err.message, 'error')
    queue.value = []
  } finally {
    loading.value = false
  }
}

async function answer(quality) {
  if (!current.value || answering.value) return
  answering.value = true
  try {
    const res = await api.post('/api/review/answer', {
      card_id: current.value.id,
      quality
    })
    reviewed.value.push({ quality, label: res.label })
    remainingDue.value = res.remaining_due
    store.notify(`已记录「${res.label}」：${res.interval_days} 天后再复习（EF ${res.ef}）`, 'success')
    index.value += 1
    revealed.value = false
    if (index.value >= queue.value.length) finished.value = true
  } catch (err) {
    store.notify(err.message, 'error')
  } finally {
    answering.value = false
  }
}

function reload() {
  load()
}

function onKey(event) {
  if (!current.value || finished.value || loading.value) return
  if (event.code === 'Space') {
    event.preventDefault()
    if (!revealed.value) revealed.value = true
    return
  }
  if (!revealed.value) return
  const map = { 1: 0, 2: 3, 3: 4, 4: 5 }
  if (map[event.key] !== undefined) answer(map[event.key])
}

onMounted(() => {
  load()
  window.addEventListener('keydown', onKey)
})
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>
