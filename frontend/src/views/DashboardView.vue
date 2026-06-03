<template>
  <div class="page-shell">
    <div class="stats-grid">
      <article class="stat-card">
        <div class="stat-label">总检测次数</div>
        <div class="stat-value">{{ stats.total_detections }}</div>
      </article>
      <article class="stat-card">
        <div class="stat-label">活跃告警</div>
        <div class="stat-value danger">{{ stats.active_alerts }}</div>
      </article>
      <article class="stat-card">
        <div class="stat-label">在线站点</div>
        <div class="stat-value">{{ stats.sites_online }}</div>
      </article>
      <article class="stat-card">
        <div class="stat-label">系统健康</div>
        <div class="stat-value" :class="{ success: healthStatus === 'ok', danger: healthStatus !== 'ok' }">
          {{ healthStatus === 'ok' ? '正常' : '异常' }}
        </div>
      </article>
    </div>

    <el-card shadow="never" class="surface-card">
      <div class="table-header">
        <div>
          <h3>实时告警日志</h3>
        </div>
      </div>

      <el-empty v-if="alerts.length === 0" description="暂无告警" />
      <ul v-else class="log-list">
        <li v-for="(item, idx) in alerts" :key="idx">{{ item }}</li>
      </ul>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { http } from '../api/http'
import { getSession } from '../auth/session'

const session = ref(getSession())
const healthStatus = ref('unknown')
const stats = ref({
  total_detections: 0,
  active_alerts: 0,
  sites_online: 0
})
const alerts = ref([])

const loadHealth = async () => {
  try {
    const { data } = await http.get('/health')
    healthStatus.value = data.status
  } catch {
    healthStatus.value = 'down'
  }
}

const loadStats = async () => {
  try {
    const { data } = await http.get('/api/v1/stats')
    stats.value = data
  } catch {
    // keep defaults when backend is unavailable
  }
}

const connectWebsocket = () => {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const ws = new WebSocket(`${protocol}://${window.location.hostname}:8000/ws/alerts`)

  ws.onopen = () => ws.send('ping')
  ws.onmessage = (event) => {
    alerts.value.unshift(event.data)
    alerts.value = alerts.value.slice(0, 20)
  }
}

onMounted(() => {
  loadHealth()
  loadStats()
  connectWebsocket()
})
</script>

<style scoped>
.log-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.log-list li {
  padding: 12px 0;
  border-bottom: 1px solid rgba(107, 125, 148, 0.14);
  color: #32485f;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
}

.log-list li:last-child {
  border-bottom: none;
}
</style>
