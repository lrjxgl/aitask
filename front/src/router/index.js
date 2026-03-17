import { createRouter, createWebHistory } from 'vue-router'
import Home from '../views/Home.vue'

const routes = [
  {
    path: '/',
    name: 'Home',
    component: Home
  },
  {
    path: '/tools',
    name: 'Tools',
    component: () => import('../views/Tools.vue')
  },
  {
    path: '/skills',
    name: 'Skills',
    component: () => import('../views/Skills.vue')
  },
  {
    path: '/apps',
    name: 'Apps',
    component: () => import('../views/Apps.vue')
  },
  {
    path: '/sessions',
    name: 'Sessions',
    component: () => import('../views/Sessions.vue')
  },
  {
    path: '/commands',
    name: 'Commands',
    component: () => import('../views/Commands.vue')
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
