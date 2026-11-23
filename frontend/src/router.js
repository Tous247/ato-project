import { createRouter, createWebHashHistory } from 'vue-router'
import LoginView from './views/LoginView.vue'
import DecksView from './views/DecksView.vue'
import DeckDetailView from './views/DeckDetailView.vue'
import ReviewView from './views/ReviewView.vue'
import StatsView from './views/StatsView.vue'
import { getToken } from './api'

const routes = [
  { path: '/', redirect: '/decks' },
  { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
  { path: '/decks', name: 'decks', component: DecksView },
  { path: '/decks/:id', name: 'deck-detail', component: DeckDetailView, props: true },
  { path: '/review', name: 'review', component: ReviewView },
  { path: '/stats', name: 'stats', component: StatsView },
  { path: '/:pathMatch(.*)*', redirect: '/decks' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to) => {
  const logged = !!getToken()
  if (!to.meta.public && !logged) return { name: 'login' }
  if (to.name === 'login' && logged) return { name: 'decks' }
  return true
})

export default router
