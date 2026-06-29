import { createRouter, createWebHashHistory } from 'vue-router'
import Workbench from '../views/Workbench.vue'
import Conversation from '../views/Conversation.vue'
import History from '../views/History.vue'
import Report from '../views/Report.vue'
import Settings from '../views/Settings.vue'

const routes = [
  {
    path: '/',
    name: 'Workbench',
    component: Workbench,
    meta: { title: '工作台' }
  },
  {
    path: '/conversation/:id',
    name: 'Conversation',
    component: Conversation,
    meta: { title: '实时对话' }
  },
  {
    path: '/history',
    name: 'History',
    component: History,
    meta: { title: '历史记录' }
  },
  {
    path: '/report/:id',
    name: 'Report',
    component: Report,
    meta: { title: '评估报告' }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: Settings,
    meta: { title: '系统设置' }
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
