<template>
  <div class="app-shell">
    <aside class="app-sidebar">
      <div class="brand-block">
        <div class="brand-kicker">System Console</div>
        <div class="brand-title">轨交工具智控台</div>
      </div>

      <div class="menu-caption">Navigation</div>
      <el-menu :default-active="activeMenu" class="nav-menu" router>
        <template v-for="item in visibleMenus" :key="item.path">
          <el-sub-menu v-if="item.children" :index="item.path">
            <template #title>
              <el-icon>
                <component :is="item.icon" />
              </el-icon>
              <span>{{ item.label }}</span>
            </template>
            <el-menu-item
              v-for="child in item.children"
              :key="child.path"
              :index="child.path"
            >
              {{ child.label }}
            </el-menu-item>
          </el-sub-menu>

          <el-menu-item v-else :index="item.path" class="nav-item">
            <el-icon>
              <component :is="item.icon" />
            </el-icon>
            <span>{{ item.label }}</span>
          </el-menu-item>
        </template>
      </el-menu>

      <div class="sidebar-note">
        <span>当前会话</span>
        <strong>{{ session?.displayName || '未登录' }}</strong>
        <small>{{ session?.role || '访客' }}</small>
      </div>
    </aside>

    <section class="app-main">
      <header class="app-topbar">
        <div>
          <h1 class="topbar-title">{{ pageInfo.title }}</h1>
        </div>

        <div class="topbar-actions">
          <div class="meta-chip">
            <span>角色</span>
            <strong>{{ session?.role || '未登录' }}</strong>
          </div>
          <div class="meta-chip highlighted">
            <span>本地时间</span>
            <strong>{{ currentTime }}</strong>
          </div>
          <el-button size="large" type="danger" plain @click="logout">退出</el-button>
        </div>
      </header>

      <main class="app-content">
        <router-view v-slot="{ Component }">
          <transition name="view-fade" mode="out-in">
            <component :is="Component" :key="route.fullPath" />
          </transition>
        </router-view>
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Box,
  CircleCheck,
  Lock,
  Setting,
  List
} from '@element-plus/icons-vue'
import { clearSession, getSession } from '../auth/session'

const route = useRoute()
const router = useRouter()
const session = ref(getSession())
const now = ref(new Date())

const menuItems = [
  {
    path: 'tool-group',
    label: '工具管理',
    icon: Box,
    permission: '工具管理',
    children: [
      { path: '/tool-recognition', label: '工具台账' },
      { path: '/tool-overview', label: '数据总览' }
    ]
  },
  {
    path: '/tool-count',
    label: '工具识别',
    icon: CircleCheck,
    permission: '工具识别'
  },
  {
    path: '/maintenance-tasks',
    label: '检修任务',
    icon: List,
    permission: '工具管理',
    // 管理员和检修主管可见
    visibleFor: (s) => s?.roleKey === 'admin' || s?.position === '检修主管'
  },
  {
    path: '/my-task',
    label: '我的任务',
    icon: List,
    permission: '我的任务',
    // 检修员可见
    visibleFor: (s) => s?.position === '检修员'
  },
  {
    path: '/permission-management',
    label: '用户管理',
    icon: Lock,
    permission: '用户管理'
  },
  {
    path: '/system-settings',
    label: '系统设置',
    icon: Setting,
    permission: '系统设置'
  }
]

const infoMap = {
  '/no-permission': {
    title: '暂无功能权限',
    desc: '当前账号已登录，但未分配可访问的业务模块。'
  },
  '/tool-recognition': {
    title: '工具台账',
    desc: '维护工具台账、工具类型及库存信息。'
  },
  '/tool-overview': {
    title: '数据总览',
    desc: '工具类型分布与库存数据概览。'
  },
  '/tool-count': {
    title: '工具识别',
    desc: '对比检修前后图片中的工具数量和差异结果。'
  },
  '/permission-management': {
    title: '用户管理',
    desc: '维护账号信息、角色及模块权限。'
  },
  '/system-settings': {
    title: '系统设置',
    desc: '维护系统策略、类型字典及操作日志。'
  },
  '/maintenance-tasks': {
    title: '检修任务管理',
    desc: '创建、下发和管理检修任务。'
  },
  '/my-task': {
    title: '我的任务',
    desc: '查看分配给自己的检修任务。'
  }
}

const activeMenu = computed(() => route.path)

const hasPermission = (perm) => {
  if (!session.value) return false
  if (session.value.roleKey === 'admin' || session.value.username === 'admin') return true
  return (session.value.permissions || []).includes(perm)
}

const visibleMenus = computed(() =>
  menuItems.filter((item) => {
    // 优先使用职位/角色可见性判断
    if (item.visibleFor) return item.visibleFor(session.value)
    // 否则走权限判断
    return hasPermission(item.permission)
  })
)

const pageInfo = computed(() => {
  return infoMap[route.path] || {
    title: '控制台',
    desc: '系统业务模块控制台。'
  }
})

const currentTime = computed(() => {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  }).format(now.value)
})

let timer = null

const logout = () => {
  clearSession()
  ElMessage.success('已退出登录')
  router.replace('/login')
}

onMounted(() => {
  timer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
})

onBeforeUnmount(() => {
  if (timer) {
    window.clearInterval(timer)
  }
})
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 284px minmax(0, 1fr);
  gap: 18px;
  padding: 18px;
}

.app-sidebar {
  position: sticky;
  top: 18px;
  height: calc(100vh - 36px);
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 22px 18px;
  border-radius: 30px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background:
    radial-gradient(circle at top, rgba(18, 202, 212, 0.16), transparent 30%),
    linear-gradient(180deg, #08172b 0%, #0d2841 56%, #12394d 100%);
  box-shadow: 0 30px 80px rgba(7, 19, 35, 0.34);
  color: #f2fbfd;
}

.brand-block {
  padding: 10px 8px 22px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.brand-kicker {
  display: inline-flex;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
  font-size: 12px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.brand-title {
  margin-top: 18px;
  font-size: 28px;
  line-height: 1.1;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.brand-desc {
  margin: 12px 0 0;
  color: rgba(242, 251, 253, 0.7);
  line-height: 1.75;
  font-size: 14px;
}

.menu-caption {
  padding: 0 10px;
  color: rgba(242, 251, 253, 0.48);
  font-size: 12px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.nav-menu {
  background: transparent;
}

.nav-item {
  height: 52px;
  margin-bottom: 8px;
  border-radius: 18px;
  color: rgba(242, 251, 253, 0.76);
  transition:
    transform 200ms ease,
    background-color 200ms ease,
    color 200ms ease;
}

.nav-item:hover {
  transform: translateX(4px);
}

.nav-menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
}

.nav-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(135deg, rgba(18, 202, 212, 0.18), rgba(255, 255, 255, 0.1));
  color: #ffffff;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.1);
}

.nav-menu :deep(.el-icon) {
  font-size: 18px;
}

/* 子菜单容器 */
.nav-menu :deep(.el-menu--inline) {
  background: transparent !important;
}

/* 子菜单标题 */
.nav-menu :deep(.el-sub-menu__title) {
  color: rgba(242, 251, 253, 0.76) !important;
  border-radius: 18px;
  height: 52px;
  margin-bottom: 8px;
  transition: transform 200ms ease, background-color 200ms ease, color 200ms ease;
}

.nav-menu :deep(.el-sub-menu__title):hover {
  background: rgba(255, 255, 255, 0.08) !important;
  color: #ffffff !important;
  transform: translateX(4px);
}

.nav-menu :deep(.el-sub-menu.is-opened .el-sub-menu__title) {
  color: #ffffff !important;
}

/* 子菜单项 - 缩进且半透明 */
.nav-menu :deep(.el-sub-menu .el-menu-item) {
  color: rgba(242, 251, 253, 0.56) !important;
  height: 44px;
  line-height: 44px;
  padding-left: 52px !important;
  border-radius: 14px;
  margin: 2px 8px;
}

.nav-menu :deep(.el-sub-menu .el-menu-item):hover {
  background: rgba(255, 255, 255, 0.06) !important;
  color: rgba(242, 251, 253, 0.85) !important;
}

.nav-menu :deep(.el-sub-menu .el-menu-item.is-active) {
  background: linear-gradient(135deg, rgba(18, 202, 212, 0.14), rgba(255, 255, 255, 0.06));
  color: #ffffff !important;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08);
}

.sidebar-note {
  margin-top: auto;
  padding: 18px;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.sidebar-note span,
.sidebar-note small {
  display: block;
  color: rgba(242, 251, 253, 0.6);
}

.sidebar-note strong {
  display: block;
  margin: 8px 0 4px;
  font-size: 18px;
}

.app-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.app-topbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  padding: 24px 28px;
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.64);
  border: 1px solid rgba(255, 255, 255, 0.68);
  box-shadow: 0 20px 48px rgba(15, 31, 54, 0.08);
  backdrop-filter: blur(20px);
}

.topbar-title {
  margin: 0 0 8px;
  font-size: clamp(28px, 4vw, 36px);
  line-height: 1.08;
  color: #102033;
}

.topbar-desc {
  margin: 0;
  max-width: 680px;
  color: #637489;
  line-height: 1.75;
}

.topbar-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 12px;
}

.meta-chip {
  min-width: 132px;
  padding: 11px 14px;
  border-radius: 18px;
  border: 1px solid rgba(111, 126, 150, 0.18);
  background: rgba(255, 255, 255, 0.74);
}

.meta-chip span {
  display: block;
  color: #72839a;
  font-size: 12px;
}

.meta-chip strong {
  display: block;
  margin-top: 6px;
  color: #102033;
  font-size: 16px;
}

.meta-chip.highlighted {
  background: rgba(15, 143, 149, 0.1);
  border-color: rgba(15, 143, 149, 0.16);
}

.app-content {
  min-width: 0;
}

.view-fade-enter-active,
.view-fade-leave-active {
  transition: opacity 220ms ease, transform 220ms ease;
}

.view-fade-enter-from,
.view-fade-leave-to {
  opacity: 0;
  transform: translateY(12px);
}

@media (max-width: 1180px) {
  .app-shell {
    grid-template-columns: 1fr;
  }

  .app-sidebar {
    position: static;
    height: auto;
  }
}

@media (max-width: 768px) {
  .app-shell {
    padding: 12px;
    gap: 12px;
  }

  .app-sidebar,
  .app-topbar {
    border-radius: 24px;
  }

  .app-topbar {
    padding: 20px;
    flex-direction: column;
  }

  .topbar-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .meta-chip {
    flex: 1 1 160px;
  }
}
</style>
