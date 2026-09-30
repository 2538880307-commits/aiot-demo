<template>
  <div class="page-shell">
    <section class="section-stack">
      <!-- 统计卡片 -->
      <div class="stat-cards">
        <el-card shadow="never" class="surface-card stat-card">
          <div class="stat-num">{{ stats.assigned }}</div>
          <div class="stat-label">待领取</div>
        </el-card>
        <el-card shadow="never" class="surface-card stat-card">
          <div class="stat-num">{{ stats.accepted }}</div>
          <div class="stat-label">进行中</div>
        </el-card>
        <el-card shadow="never" class="surface-card stat-card">
          <div class="stat-num">{{ stats.completed }}</div>
          <div class="stat-label">已完成</div>
        </el-card>
      </div>

      <!-- 任务列表 -->
      <el-card shadow="never" class="surface-card">
        <div class="panel-head">
          <h3>我的任务</h3>
          <el-radio-group v-model="statusFilter" size="small" @change="fetchTasks">
            <el-radio-button label="">全部</el-radio-button>
            <el-radio-button label="assigned">待领取</el-radio-button>
            <el-radio-button label="accepted">进行中</el-radio-button>
            <el-radio-button label="completed">已完成</el-radio-button>
          </el-radio-group>
        </div>

        <el-table :data="tasks" stripe style="width: 100%" v-loading="loading">
          <el-table-column prop="title" label="任务标题" min-width="180" />
          <el-table-column label="检修时间" width="200">
            <template #default="{ row }">
              {{ fmtTime(row.start_time) }} ~ {{ fmtTime(row.end_time) }}
            </template>
          </el-table-column>
          <el-table-column prop="creator" label="下发人" width="100" />
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="viewTask(row)">详情</el-button>
              <el-button v-if="row.status === 'assigned'" link type="success" @click="acceptTask(row)">领取</el-button>
              <el-button v-if="row.status === 'accepted'" link type="primary" @click="completeTask(row)">完成</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </section>

    <!-- 详情抽屉 -->
    <el-drawer v-model="showDetail" title="任务详情" direction="rtl" size="560px" append-to-body>
      <div v-if="detail" class="detail-body">
        <div class="detail-row"><span class="label">标题：</span><span>{{ detail.title }}</span></div>
        <div class="detail-row"><span class="label">描述：</span><span>{{ detail.description || '无' }}</span></div>
        <div class="detail-row"><span class="label">状态：</span><el-tag :type="statusTagType(detail.status)" size="small">{{ statusLabel(detail.status) }}</el-tag></div>
        <div class="detail-row"><span class="label">检修时间：</span><span>{{ fmtTime(detail.start_time) }} ~ {{ fmtTime(detail.end_time) }}</span></div>
        <div class="detail-row"><span class="label">下发人：</span><span>{{ detail.creator }}</span></div>
        <div class="detail-section">
          <div class="label">所需工具：</div>
          <el-table :data="detail.tools_required || []" border size="small" style="margin-top: 8px;">
            <el-table-column prop="tool_name" label="工具名称" />
            <el-table-column prop="quantity" label="数量" width="80" align="center" />
          </el-table>
        </div>
        <div class="detail-actions" v-if="detail.status === 'assigned' || detail.status === 'accepted'">
          <el-button v-if="detail.status === 'assigned'" type="success" @click="acceptTaskFromDetail" style="margin-top: 16px; width: 100%;">领取任务</el-button>
          <el-button v-if="detail.status === 'accepted'" type="primary" @click="completeTaskFromDetail" style="margin-top: 16px; width: 100%;">标记完成</el-button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { http } from '../../api/http'
import { getSession } from '../../auth/session'

const session = getSession()
const loading = ref(false)
const tasks = ref([])
const statusFilter = ref('')
const showDetail = ref(false)
const detail = ref(null)

const stats = reactive({ assigned: 0, accepted: 0, completed: 0 })

async function fetchTasks() {
  loading.value = true
  try {
    const { data } = await http.get('/api/v1/maintenance-tasks', {
      params: {
        requester_username: session?.username || '',
        status: statusFilter.value,
      }
    })
    tasks.value = data.items || []
    // 更新统计
    stats.assigned = tasks.value.filter(t => t.status === 'assigned').length
    stats.accepted = tasks.value.filter(t => t.status === 'accepted').length
    stats.completed = tasks.value.filter(t => t.status === 'completed').length
  } finally {
    loading.value = false
  }
}

// 首次加载时获取全部数据用于统计
onMounted(() => fetchTasks())

async function viewTask(row) {
  try {
    const { data } = await http.get(`/api/v1/maintenance-tasks/${row.id}`, {
      params: { requester_username: session?.username || '' }
    })
    detail.value = data
    showDetail.value = true
  } catch {
    ElMessage.error('获取任务详情失败')
  }
}

async function acceptTask(row) {
  try {
    await ElMessageBox.confirm(`确认领取任务「${row.title}」？`, '提示')
    await http.put(`/api/v1/maintenance-tasks/${row.id}/accept`, null, {
      params: { requester_username: session?.username || '' }
    })
    ElMessage.success('已领取任务')
    fetchTasks()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error('领取任务失败')
    }
  }
}
function acceptTaskFromDetail() {
  if (detail.value) acceptTask(detail.value)
}

async function completeTask(row) {
  try {
    await ElMessageBox.confirm(`确认完成任务「${row.title}」？`, '提示', { type: 'info' })
    await http.put(`/api/v1/maintenance-tasks/${row.id}/complete`, null, {
      params: { requester_username: session?.username || '' }
    })
    ElMessage.success('任务已标记为完成')
    fetchTasks()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error('完成任务失败')
    }
  }
}
function completeTaskFromDetail() {
  if (detail.value) completeTask(detail.value)
}

function statusLabel(s) {
  return { draft: '草稿', assigned: '待领取', accepted: '进行中', completed: '已完成', cancelled: '已取消' }[s] || s
}
function statusTagType(s) {
  return { draft: 'info', assigned: 'warning', accepted: '', completed: 'success', cancelled: 'danger' }[s] || ''
}
function fmtTime(t) {
  if (!t) return '-'
  return t.replace('T', ' ').slice(0, 16)
}
</script>

<style scoped>
.stat-cards { display: flex; gap: 16px; margin-bottom: 20px; }
.stat-card { flex: 1; text-align: center; padding: 8px 12px; cursor: default; }
.stat-num { font-size: 28px; font-weight: 600; color: var(--el-color-primary); line-height: 1.2; }
.stat-label { font-size: 13px; color: var(--el-text-color-secondary); margin-top: 4px; }

.detail-body { padding: 4px 0; }
.detail-row { margin-bottom: 12px; line-height: 1.6; }
.detail-row .label { color: var(--el-text-color-secondary); font-weight: 500; display: inline-block; min-width: 80px; }
.detail-section { margin-top: 16px; }
.detail-section .label { color: var(--el-text-color-secondary); font-weight: 500; margin-bottom: 4px; display: block; }
.detail-actions { border-top: 1px solid var(--el-border-color-lighter); padding-top: 16px; margin-top: 24px; }
</style>
