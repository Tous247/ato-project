<template>
  <section>
    <p class="muted"><router-link to="/decks">← 返回卡组列表</router-link></p>

    <div class="row-between">
      <div>
        <h1>{{ deck.name }}</h1>
        <p class="muted">
          {{ deck.description || '暂无描述' }} · 共 {{ deck.card_count }} 张卡片 · 今日待复习
          {{ deck.due_count }} 张
        </p>
      </div>
      <router-link :to="`/review?deck=${deck.id}`" class="btn btn-primary">复习本卡组</router-link>
    </div>

    <div class="card" style="margin-top: 16px">
      <h2>手动添加卡片</h2>
      <form @submit.prevent="createCard">
        <label class="field">
          <span>正面（问题）</span>
          <input v-model="cardForm.front" class="input" placeholder="如：TCP 三次握手的作用是什么？" />
        </label>
        <label class="field">
          <span>背面（答案）</span>
          <textarea v-model="cardForm.back" class="input" placeholder="如：确认双方收发能力，建立可靠连接"></textarea>
        </label>
        <label class="field">
          <span>标签（可选，逗号分隔）</span>
          <input v-model="cardForm.tags" class="input" placeholder="如：网络,第3章" />
        </label>
        <p v-if="cardError" class="error">{{ cardError }}</p>
        <button class="btn btn-primary" :disabled="savingCard">
          {{ savingCard ? '保存中…' : '添加卡片' }}
        </button>
      </form>
    </div>

    <details class="panel">
      <summary>
        AI 生成卡片（DeepSeek）
        <span class="badge" :class="ai.enabled ? 'ok' : 'warn'">
          {{ ai.enabled ? '已连接 ' + ai.model : '未配置 Key，走本地规则' }}
        </span>
      </summary>
      <p class="hint">粘贴课堂笔记 / PPT 文字，系统抽取问答卡片；生成结果需你确认后才能入库。</p>
      <label class="field">
        <span>学习材料（至少 10 字，建议 200-2000 字）</span>
        <textarea v-model="aiText" class="input" style="min-height: 150px"></textarea>
      </label>
      <div class="row">
        <label class="field" style="margin: 0">
          <span>最多生成</span>
          <input v-model.number="aiMax" type="number" min="1" max="30" class="input" style="width: 96px" />
        </label>
        <button class="btn btn-primary" :disabled="generating" @click="generate">
          {{ generating ? '生成中…' : '生成卡片' }}
        </button>
        <button class="btn" :disabled="generating" @click="fillSample">填入示例笔记</button>
      </div>

      <div v-if="aiWarning" class="warning-box">{{ aiWarning }}</div>

      <div v-if="preview.length" style="margin-top: 14px">
        <div class="row-between">
          <h3>生成结果（{{ preview.length }} 张，可编辑）</h3>
          <div class="row">
            <button class="btn btn-sm" @click="preview = []">清空</button>
            <button class="btn btn-primary btn-sm" :disabled="savingPreview" @click="savePreview">
              {{ savingPreview ? '入库中…' : '勾选的卡片入库' }}
            </button>
          </div>
        </div>
        <table class="table">
          <thead>
            <tr>
              <th style="width: 40px"></th>
              <th style="width: 38%">正面</th>
              <th>背面</th>
              <th style="width: 60px"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, index) in preview" :key="index">
              <td><input v-model="item.selected" type="checkbox" /></td>
              <td><input v-model="item.front" class="input" /></td>
              <td><textarea v-model="item.back" class="input"></textarea></td>
              <td>
                <button class="btn btn-sm btn-danger" @click="preview.splice(index, 1)">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>

    <details class="panel">
      <summary>CSV 导入 / 导出</summary>
      <p class="hint">
        导出带 UTF-8 BOM，Excel 直接打开中文不乱码；导入支持中文表头（正面/背面/标签）或
        front,back,tags。
      </p>
      <div class="row">
        <button class="btn" @click="exportCsv">导出 CSV</button>
        <input type="file" accept=".csv,text/csv" @change="readCsvFile" />
      </div>
      <label class="field" style="margin-top: 12px">
        <span>或直接粘贴 CSV 文本</span>
        <textarea v-model="csvText" class="input" style="min-height: 120px"></textarea>
      </label>
      <p v-if="csvError" class="error">{{ csvError }}</p>
      <button class="btn btn-primary" :disabled="importing || !csvText" @click="importCsv">
        {{ importing ? '导入中…' : '导入卡片' }}
      </button>
    </details>

    <div class="card" style="margin-top: 16px">
      <div class="row-between">
        <h2>卡片列表（{{ cards.length }}）</h2>
        <div class="row">
          <input
            v-model.trim="search"
            class="input"
            style="width: 220px"
            placeholder="搜索问题 / 答案 / 标签"
            @keyup.enter="loadCards"
          />
          <button class="btn" @click="loadCards">搜索</button>
        </div>
      </div>

      <p v-if="cardsError" class="error">{{ cardsError }}</p>
      <div v-if="!cards.length" class="empty">还没有卡片，先手动添加或用 AI 生成。</div>
      <table v-else class="table">
        <thead>
          <tr>
            <th style="width: 32%">正面</th>
            <th>背面</th>
            <th style="width: 150px">状态</th>
            <th style="width: 120px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="card in cards" :key="card.id">
            <td>
              <input v-if="editingId === card.id" v-model="editForm.front" class="input" />
              <template v-else>{{ card.front }}</template>
            </td>
            <td>
              <textarea v-if="editingId === card.id" v-model="editForm.back" class="input"></textarea>
              <template v-else>{{ card.back }}</template>
            </td>
            <td>
              <span class="badge">{{ sourceLabel(card.source) }}</span>
              <div class="muted">间隔 {{ card.interval_days }} 天 · EF {{ card.ef }}</div>
              <div class="muted">到期 {{ card.due_date }}</div>
            </td>
            <td>
              <template v-if="editingId === card.id">
                <button class="btn btn-sm btn-primary" @click="saveEdit(card)">保存</button>
                <button class="btn btn-sm" @click="editingId = null">取消</button>
              </template>
              <template v-else>
                <button class="btn btn-sm" @click="startEdit(card)">编辑</button>
                <button class="btn btn-sm btn-danger" @click="removeCard(card)">删除</button>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { store } from '../store'

const props = defineProps({ id: { type: String, required: true } })

const deck = reactive({ id: null, name: '', description: '', card_count: 0, due_count: 0 })
const ai = reactive({ enabled: false, model: 'deepseek-chat' })
const cards = ref([])
const cardsError = ref('')
const search = ref('')

const cardForm = reactive({ front: '', back: '', tags: '' })
const cardError = ref('')
const savingCard = ref(false)

const aiText = ref('')
const aiMax = ref(10)
const generating = ref(false)
const preview = ref([])
const aiWarning = ref('')
const savingPreview = ref(false)

const csvText = ref('')
const csvError = ref('')
const importing = ref(false)

const editingId = ref(null)
const editForm = reactive({ front: '', back: '' })

const SAMPLE = [
  'TCP 三次握手用于在客户端与服务端之间建立可靠连接。',
  '第一次握手：客户端发送 SYN 报文（序列号 seq=x），进入 SYN_SENT 状态。',
  '第二次握手：服务端回复 SYN+ACK 报文（seq=y, ack=x+1），进入 SYN_RCVD 状态。',
  '第三次握手：客户端发送 ACK（ack=y+1），双方进入 ESTABLISHED 状态。',
  '三次握手的目的是确认双方的发送与接收能力都正常，并同步初始序列号。',
  '四次挥手用于断开连接，因为 TCP 是全双工，两个方向需要各自关闭一次。'
].join('')

async function loadDeck() {
  try {
    Object.assign(deck, await api.get(`/api/decks/${props.id}`))
  } catch (err) {
    store.notify(err.message, 'error')
  }
}

async function loadCards() {
  cardsError.value = ''
  try {
    const query = search.value ? `?q=${encodeURIComponent(search.value)}` : ''
    cards.value = await api.get(`/api/decks/${props.id}/cards${query}`)
  } catch (err) {
    cardsError.value = err.message
    cards.value = []
  }
}

async function loadAiStatus() {
  try {
    Object.assign(ai, await api.get('/api/ai/status'))
  } catch (err) {
    /* 状态获取失败不影响主流程 */
  }
}

async function createCard() {
  cardError.value = ''
  if (!cardForm.front.trim()) {
    cardError.value = '卡片正面不能为空'
    return
  }
  if (!cardForm.back.trim()) {
    cardError.value = '卡片背面不能为空'
    return
  }
  savingCard.value = true
  try {
    await api.post(`/api/decks/${props.id}/cards`, {
      front: cardForm.front,
      back: cardForm.back,
      tags: cardForm.tags
    })
    cardForm.front = ''
    cardForm.back = ''
    cardForm.tags = ''
    store.notify('卡片已添加，今天即可复习', 'success')
    await Promise.all([loadCards(), loadDeck()])
  } catch (err) {
    cardError.value = err.message
  } finally {
    savingCard.value = false
  }
}

function sourceLabel(source) {
  if (source === 'ai') return 'AI 生成'
  if (source === 'csv') return 'CSV 导入'
  return '手动创建'
}

function fillSample() {
  aiText.value = SAMPLE
}

function startEdit(card) {
  editingId.value = card.id
  editForm.front = card.front
  editForm.back = card.back
}

async function saveEdit(card) {
  if (!editForm.front.trim()) {
    store.notify('卡片正面不能为空', 'error')
    return
  }
  try {
    await api.patch(`/api/cards/${card.id}`, { front: editForm.front, back: editForm.back })
    editingId.value = null
    store.notify('已保存修改', 'success')
    await loadCards()
  } catch (err) {
    store.notify(err.message, 'error')
  }
}

async function removeCard(card) {
  if (!window.confirm('确定删除这张卡片吗？')) return
  try {
    await api.del(`/api/cards/${card.id}`)
    store.notify('卡片已删除', 'success')
    await Promise.all([loadCards(), loadDeck()])
  } catch (err) {
    store.notify(err.message, 'error')
  }
}

async function generate() {
  aiWarning.value = ''
  if (!aiText.value.trim() || aiText.value.trim().length < 10) {
    store.notify('学习材料内容不能为空，且至少 10 个字', 'error')
    return
  }
  generating.value = true
  try {
    const result = await api.post('/api/ai/generate', {
      text: aiText.value,
      max_cards: aiMax.value
    })
    preview.value = result.cards.map((card) => ({ ...card, selected: true }))
    aiWarning.value = result.warning || ''
    if (!result.cards.length) {
      aiWarning.value = 'AI 未返回可用卡片，请调整材料内容后重试'
    } else if (result.mode === 'deepseek') {
      store.notify(`DeepSeek 生成成功：${result.cards.length} 张卡片`, 'success')
    } else {
      store.notify('已使用本地规则拆卡（质量较低，建议配置 API Key）', 'warn')
    }
  } catch (err) {
    aiWarning.value = err.message
    store.notify(err.message, 'error')
  } finally {
    generating.value = false
  }
}

async function savePreview() {
  const selected = preview.value.filter(
    (item) => item.selected && item.front.trim() && item.back.trim()
  )
  if (!selected.length) {
    store.notify('请至少勾选一张正面与背面都不为空的卡片', 'warn')
    return
  }
  savingPreview.value = true
  try {
    const payload = {
      cards: selected.map(({ front, back, tags }) => ({
        front,
        back,
        tags: tags || ''
      }))
    }
    const res = await api.post(`/api/decks/${props.id}/cards/bulk?source=ai`, payload)
    store.notify(`已入库 ${res.created} 张卡片`, 'success')
    preview.value = []
    await Promise.all([loadCards(), loadDeck()])
  } catch (err) {
    store.notify(err.message, 'error')
  } finally {
    savingPreview.value = false
  }
}

async function exportCsv() {
  try {
    await api.downloadCsv(`/api/decks/${props.id}/export.csv`, `${deck.name || 'cards'}.csv`)
    store.notify('已导出 CSV', 'success')
  } catch (err) {
    store.notify(err.message, 'error')
  }
}

function readCsvFile(event) {
  const file = event.target.files && event.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    csvText.value = String(reader.result || '')
    csvError.value = ''
  }
  reader.readAsText(file, 'UTF-8')
}

async function importCsv() {
  csvError.value = ''
  importing.value = true
  try {
    const res = await api.post(`/api/decks/${props.id}/import`, { csv_text: csvText.value })
    store.notify(`已导入 ${res.created} 张卡片`, 'success')
    csvText.value = ''
    await Promise.all([loadCards(), loadDeck()])
  } catch (err) {
    csvError.value = err.message
  } finally {
    importing.value = false
  }
}

onMounted(() => {
  loadDeck()
  loadCards()
  loadAiStatus()
})
</script>
