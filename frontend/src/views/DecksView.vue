<template>
  <section>
    <div class="row-between">
      <div>
        <h1>我的卡组</h1>
        <p class="muted">共 {{ decks.length }} 个卡组，今日待复习 {{ totalDue }} 张</p>
      </div>
      <div class="row">
        <button class="btn" :disabled="loading" @click="loadDecks">刷新</button>
        <button class="btn btn-primary" @click="showCreate = !showCreate">
          {{ showCreate ? '取消' : '+ 新建卡组' }}
        </button>
      </div>
    </div>

    <div v-if="showCreate" class="card">
      <h2>新建卡组</h2>
      <form class="row" style="align-items: flex-end" @submit.prevent="createDeck">
        <label class="field" style="margin: 0; flex: 1; min-width: 190px">
          <span>卡组名称</span>
          <input v-model.trim="newDeck.name" class="input" placeholder="如：计算机网络-第3章" />
        </label>
        <label class="field" style="margin: 0; flex: 2; min-width: 220px">
          <span>描述（可选）</span>
          <input v-model.trim="newDeck.description" class="input" placeholder="考试重点、章节说明" />
        </label>
        <button class="btn btn-primary" :disabled="creating">
          {{ creating ? '创建中…' : '创建' }}
        </button>
      </form>
      <p v-if="createError" class="error">{{ createError }}</p>
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="!decks.length" class="card empty">
      还没有卡组。点击右上角“新建卡组”开始，例如「计算机网络-第3章」。
    </div>
    <div v-else class="grid cols-2" style="margin-top: 16px">
      <div v-for="deck in decks" :key="deck.id" class="card deck-card" @click="openDeck(deck.id)">
        <div class="row-between">
          <h3>{{ deck.name }}</h3>
          <span class="badge" :class="deck.due_count ? 'warn' : 'ok'">
            {{ deck.due_count ? `待复习 ${deck.due_count}` : '今日已完成' }}
          </span>
        </div>
        <p class="muted">{{ deck.description || '暂无描述' }}</p>
        <div class="row-between">
          <span class="muted">共 {{ deck.card_count }} 张卡片</span>
          <button class="btn btn-sm btn-danger" @click.stop="removeDeck(deck)">删除</button>
        </div>
      </div>
    </div>

    <div v-if="decks.length" class="card" style="margin-top: 16px">
      <div class="row-between">
        <div>
          <h2>开始复习</h2>
          <p class="muted">系统只推送“今天到期”的卡片，按 SM-2 算法安排下次复习时间。</p>
        </div>
        <router-link to="/review" class="btn btn-primary">进入复习页 →</router-link>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { store } from '../store'

const router = useRouter()
const decks = ref([])
const loading = ref(false)
const showCreate = ref(false)
const creating = ref(false)
const createError = ref('')
const newDeck = reactive({ name: '', description: '' })

const totalDue = computed(() => decks.value.reduce((sum, d) => sum + d.due_count, 0))

async function loadDecks() {
  loading.value = true
  try {
    decks.value = await api.get('/api/decks')
  } catch (err) {
    store.notify(err.message, 'error')
  } finally {
    loading.value = false
  }
}

async function createDeck() {
  createError.value = ''
  if (!newDeck.name) {
    createError.value = '卡组名称不能为空'
    return
  }
  creating.value = true
  try {
    await api.post('/api/decks', { name: newDeck.name, description: newDeck.description })
    newDeck.name = ''
    newDeck.description = ''
    showCreate.value = false
    store.notify('卡组已创建', 'success')
    await loadDecks()
  } catch (err) {
    createError.value = err.message
  } finally {
    creating.value = false
  }
}

async function removeDeck(deck) {
  if (!window.confirm(`确定删除卡组「${deck.name}」及其全部卡片吗？此操作不可恢复。`)) return
  try {
    await api.del(`/api/decks/${deck.id}`)
    store.notify('卡组已删除', 'success')
    await loadDecks()
  } catch (err) {
    store.notify(err.message, 'error')
  }
}

function openDeck(id) {
  router.push(`/decks/${id}`)
}

onMounted(loadDecks)
</script>
