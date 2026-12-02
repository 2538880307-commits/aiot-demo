import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import MainLayout from '../views/MainLayout.vue'
import NoPermissionView from '../views/NoPermissionView.vue'
import ToolRecognitionView from '../views/modules/ToolRecognitionView.vue'
import ToolOverviewView from '../views/modules/ToolOverviewView.vue'
import ToolCountView from '../views/modules/ToolCountView.vue'
import PermissionManagementView from '../views/modules/PermissionManagementView.vue'
import SystemSettingsView from '../views/modules/SystemSettingsView.vue'
import MaintenanceTaskView from '../views/modules/MaintenanceTaskView.vue'
import MyTaskView from '../views/modules/MyTaskView.vue'
import { getSession } from '../auth/session'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { requiresAuth: false }
  },
  {
    path: '/',
    component: MainLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/tool-recognition' },
      { path: 'no-permission', name: 'no-permission', component: NoPermissionView },
      { path: 'tool-recognition', name: 'tool-recognition', component: ToolRecognitionView, meta: { permission: '工具管理' } },
      { path: 'tool-overview', name: 'tool-overview', component: ToolOverviewView, meta: { permission: '工具管理' } },
      { path: 'tool-count', name: 'tool-count', component: ToolCountView, meta: { permission: '工具识别' } },
      {
        path: 'permission-management',
        name: 'permission-management',
        component: PermissionManagementView,
        meta: { permission: '用户管理' }
      },
      { path: 'system-settings', name: 'system-settings', component: SystemSettingsView, meta: { permission: '系统设置' } },
      { path: 'maintenance-tasks', name: 'maintenance-tasks', component: MaintenanceTaskView, meta: { permission: '工具管理', visibleFor: (s) => s?.roleKey === 'admin' || s?.position === '检修主管' } },
      { path: 'my-task', name: 'my-task', component: MyTaskView, meta: { permission: '工具管理', visibleFor: (s) => s?.position === '检修员' } }
    ]
  }
]

const hasPermission = (session, perm) => {
  if (!perm) return true
  if (!session) return false
  if (session.roleKey === 'admin' || session.username === 'admin') return true
  return (session.permissions || []).includes(perm)
}

const canAccess = (session, routeMeta) => {
  // 优先使用职位/角色可见性判断
  if (routeMeta.visibleFor) return routeMeta.visibleFor(session)
  // 否则走权限判断
  return hasPermission(session, routeMeta.permission)
}

const firstAllowedPath = (session) => {
  if (canAccess(session, { permission: '工具管理' })) return '/tool-recognition'
  if (hasPermission(session, '工具识别')) return '/tool-count'
  if (session?.position === '检修主管' || session?.roleKey === 'admin') return '/maintenance-tasks'
  if (session?.position === '检修员') return '/my-task'
  if (hasPermission(session, '用户管理')) return '/permission-management'
  if (hasPermission(session, '系统设置')) return '/system-settings'
  return '/no-permission'
}

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to) => {
  const session = getSession()

  if (to.meta.requiresAuth && !session) {
    return { name: 'login' }
  }

  if (to.name === 'login' && session) {
    return { path: firstAllowedPath(session) }
  }

  if (to.meta.requiresAuth && !canAccess(session, to.meta)) {
    return { path: firstAllowedPath(session) }
  }

  return true
})

export default router
