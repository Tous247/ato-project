<template>
  <section>
    <div class="row-between">
      <div>
        <h1>学习统计</h1>
        <p class="muted">数据实时来自本机 SQLite，可与数据库查询结果对照核验</p>
      </div>
      <button class="btn" @click="load">刷新</button>
    </div>

    <div v-if="loading" class="card empty">加载中…</div>
    <template v-else>
      <div class="grid cols-4" style="margin-top: 14px">
        <div class="card stat">
          <div class="value">{{ data.today_reviews }}</div>
          <div class="label">今日复习次数</div>
        </div>
        <div class="card stat">
          <div class="value">{{ data.accuracy }}%</div>
          <div class="label">正确率（记得+简单）</div>
        </div>
        <div class="card stat">
          <div class="value">{{ data.total_cards }}</div>
          <div class="label">卡片总数</div>
        </div>
        <div class="card stat">
          <div class="value">{{ data.mastered_cards }}</div>
          <div class="label">已掌握卡片</div>
        </div>
        <div class="card stat">
          <div class="value">{{ data.total_reviews }}</div>
          <div class="label">累计复习次数</div>
        </div>
        <div class="card stat">
          <div class="value">{{ data.streak_days }}</div>
          <div class="label">连续打卡天数</div>
        </div>
      </div>

      <div class="card" style="margin-top: 16px">
        <h2>近 {{ data.series.length }} 日复习量</h2>
        <div class="bar-chart">
          <div v-for="point in data.series" :key="point.date" class="bar-col">
            <div
              class="bar"
              :style="{ height: barHeight(point.count) }"
              :title="`${point.date}：${point.count} 次`"
            ></div>
            <span class="bar-label">{{ point.date.slice(5) }}</span>
            <span class="bar-label">{{ point.count }}</span>
          </div>
        </div>
        <p class="hint">掌握标准：连续答对 ≥3 次，或复习间隔已拉到 ≥21 天。</p>
      </div>

      <div class="card" style="margin-top: 16px">
        <h2>各卡组掌握度</h2>
        <div v-if="!data.decks.length" class="empty">暂无卡组</div>
        <table v-else class="table">
          <thead>
            <tr>
              <th>卡组</th>
              <th>卡片数</th>
              <th>今日待复习</th>
              <th>已掌握</th>
              <th>掌握率</th>
              <th>平均 EF</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="deck in data.decks" :key="deck.id">
              <td>
                <router-link :to="`/decks/${deck.id}`">{{ deck.name }}</router-link>
              </td>
              <td>{{ deck.card_count }}</td>
              <td>{{ deck.due_count }}</td>
              <td>{{ deck.mastered_count }}</td>
              <td>{{ deck.mastery_rate }}%</td>
              <td>{{ deck.avg_ef }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { store } from '../store'

const loading = ref(false)
const data = ref({
  today_reviews: 0,
  accuracy: 0,
  total_cards: 0,
  mastered_cards: 0,
  total_reviews: 0,
  streak_days: 0,
  series: [],
  decks: []
})

function barHeight(count) {
  const max = Math.max(...data.value.series.map((point) => point.count), 1)
  return `${Math.max(3, Math.round((count / max) * 130))}px`
}

async function load() {
  loading.value = true
  try {
    data.value = await api.get('/api/stats/overview?days=7')
  } catch (err) {
    store.notify(err.message, 'error')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
