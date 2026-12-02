<template>
  <div class="page-shell">
    <section class="section-stack">
      <!-- 任务列表 -->
      <el-card shadow="never" class="surface-card">
        <div class="panel-head">
          <h3>检修任务管理</h3>
          <el-button type="primary" @click="openCreateDialog">新建任务</el-button>
        </div>
        <el-table :data="tasks" stripe style="width: 100%" v-loading="loading">
          <el-table-column prop="title" label="任务标题" min-width="160" />
          <el-table-column label="检修时间" width="180">
            <template #default="{ row }">
              {{ fmtTime(row.start_time) }} ~ {{ fmtTime(row.end_time) }}
            </template>
          </el-table-column>
          <el-table-column label="指派人员" width="140">
            <template #default="{ row }">
              <span v-if="row.assignees && row.assignees.length">
                {{ row.assignees.join('、') }}
              </span>
              <span v-else class="text-muted">未指派</span>
            </template>
          </el-table-column>
          <el-table-column prop="creator" label="创建人" width="100" />
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="220" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="viewTask(row)">详情</el-button>
              <el-button v-if="row.status === 'draft' || row.status === 'assigned'" link type="warning" @click="openEditDialog(row)">编辑</el-button>
              <el-button v-if="row.status === 'draft' || row.status === 'assigned'" link type="success" @click="openAssignDialog(row)">下发</el-button>
              <el-button v-if="!['completed', 'cancelled'].includes(row.status)" link type="danger" @click="cancelTask(row)">取消</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <!-- 新建/编辑弹窗 -->
      <el-dialog
        v-model="showForm"
        :title="formMode === 'create' ? '新建检修任务' : '编辑检修任务'"
        width="560px"
        append-to-body
        destroy-on-close
      >
        <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
          <el-form-item label="任务标题" prop="title">
            <el-select v-model="form.title" placeholder="请选择任务标题" style="width: 100%;">
              <el-option label="日常检修" value="日常检修" />
              <el-option label="月度检修" value="月度检修" />
              <el-option label="年度检修" value="年度检修" />
              <el-option label="临时检修" value="临时检修" />
              <el-option label="专项检修" value="专项检修" />
            </el-select>
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input v-model="form.description" type="textarea" :rows="3" placeholder="请输入任务描述（选填）" maxlength="500" show-word-limit />
          </el-form-item>
          <el-form-item label="检修时间" required>
            <el-col :span="11">
              <el-form-item prop="start_time">
                <el-date-picker v-model="form.start_time" type="datetime" placeholder="开始时间" value-format="YYYY-MM-DD HH:mm:ss" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :span="2" class="text-center">~</el-col>
            <el-col :span="11">
              <el-form-item prop="end_time">
                <el-date-picker v-model="form.end_time" type="datetime" placeholder="结束时间" value-format="YYYY-MM-DD HH:mm:ss" style="width: 100%" />
              </el-form-item>
            </el-col>
          </el-form-item>
          <el-form-item label="所需工具">
            <div v-for="(tool, idx) in form.tools_required" :key="idx" class="tool-row">
              <el-select v-model="tool.tool_name" placeholder="工具名称" filterable allow-create style="width: 180px; margin-right: 8px;">
                <el-option v-for="n in nameOptions" :key="n" :label="n" :value="n" />
              </el-select>
              <el-input-number v-model="tool.quantity" :min="1" :max="999" placeholder="数量" style="width: 120px; margin-right: 8px;" />
              <el-button link type="danger" @click="removeTool(idx)">删除</el-button>
            </div>
            <el-button link type="primary" @click="addTool" style="margin-top: 4px;">+ 添加工具</el-button>
          </el-form-item>
          <el-form-item label="指派人员" prop="assignees">
            <el-select v-model="form.assignees" multiple placeholder="请选择被指派的员工" style="width: 100%;">
              <el-option v-for="u in employeeOptions" :key="u.username" :label="`${u.name} (${u.username})`" :value="u.username" />
            </el-select>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showForm = false">取消</el-button>
          <el-button type="primary" @click="submitForm" :loading="submitting">确定</el-button>
        </template>
      </el-dialog>

      <!-- 下发确认弹窗 -->
      <el-dialog v-model="showAssignDialog" title="下发任务" width="420px" append-to-body destroy-on-close>
        <p>将任务「{{ assignTarget?.title }}」下发到以下人员：</p>
        <el-select v-model="assignForm.assignees" multiple placeholder="请选择人员" style="width: 100%; margin-top: 12px;">
          <el-option v-for="u in employeeOptions" :key="u.username" :label="`${u.name} (${u.username})`" :value="u.username" />
        </el-select>
        <template #footer>
          <el-button @click="showAssignDialog = false">取消</el-button>
          <el-button type="primary" @click="confirmAssign" :loading="assigning">确认下发</el-button>
        </template>
      </el-dialog>

    </section>

      <!-- 详情抽屉 -->
      <el-drawer v-model="showDetail" title="任务详情" direction="rtl" size="560px" append-to-body>
        <div v-if="detail" class="detail-body">
          <div class="detail-row"><span class="label">标题：</span><span>{{ detail.title }}</span></div>
          <div class="detail-row"><span class="label">描述：</span><span>{{ detail.description || '无' }}</span></div>
          <div class="detail-row"><span class="label">状态：</span><el-tag :type="statusTagType(detail.status)" size="small">{{ statusLabel(detail.status) }}</el-tag></div>
          <div class="detail-row"><span class="label">检修时间：</span><span>{{ fmtTime(detail.start_time) }} ~ {{ fmtTime(detail.end_time) }}</span></div>
          <div class="detail-row"><span class="label">创建人：</span><span>{{ detail.creator }}</span></div>
          <div class="detail-row"><span class="label">指派人员：</span><span>{{ (detail.assignees || []).join('、') || '无' }}</span></div>
          <div class="detail-section">
            <div class="label">所需工具：</div>
            <el-table :data="detail.tools_required || []" border size="small" style="margin-top: 8px;">
              <el-table-column prop="tool_name" label="工具名称" />
              <el-table-column prop="quantity" label="数量" width="80" align="center" />
            </el-table>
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
const nameOptions = ref([])
const employeeOptions = ref([])

// 表单
const showForm = ref(false)
const formMode = ref('create')
const formRef = ref(null)
const submitting = ref(false)
const editId = ref(null)
const form = reactive({
  title: '',
  description: '',
  start_time: '',
  end_time: '',
  tools_required: [],
  assignees: [],
})

const rules = {
  title: [{ required: true, message: '请输入任务标题', trigger: 'blur' }],
  start_time: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  end_time: [{ required: true, message: '请选择结束时间', trigger: 'change' }],
}

// 下发
const showAssignDialog = ref(false)
const assigning = ref(false)
const assignTarget = ref(null)
const assignForm = reactive({ assignees: [] })

// 详情
const showDetail = ref(false)
const detail = ref(null)

function resetForm() {
  form.title = ''
  form.description = ''
  form.start_time = ''
  form.end_time = ''
  form.tools_required = []
  form.assignees = []
  editId.value = null
}

function openCreateDialog() {
  resetForm()
  formMode.value = 'create'
  addTool()
  showForm.value = true
}

function openEditDialog(row) {
  resetForm()
  formMode.value = 'edit'
  editId.value = row.id
  form.title = row.title
  form.description = row.description || ''
  form.start_time = row.start_time ? row.start_time.slice(0, 19) : ''
  form.end_time = row.end_time ? row.end_time.slice(0, 19) : ''
  form.tools_required = (row.tools_required || []).length > 0
    ? [...(row.tools_required || [])]
    : [{ tool_name: '', quantity: 1 }]
  form.assignees = row.assignees || []
  showForm.value = true
}

function addTool() {
  form.tools_required.push({ tool_name: '', quantity: 1 })
}

function removeTool(idx) {
  form.tools_required.splice(idx, 1)
}

async function submitForm() {
  try {
    await formRef.value.validate()
  } catch { return }

  // 校验工具列表
  const validTools = form.tools_required.filter(t => t.tool_name && t.quantity > 0)
  if (!validTools.length) {
    ElMessage.warning('请至少添加一项所需工具')
    return
  }

  submitting.value = true
  try {
    const payload = {
      ...form,
      tools_required: validTools,
    }
    if (formMode.value === 'edit') {
      await http.put(`/api/v1/maintenance-tasks/${editId.value}`, payload, {
        params: { requester_username: session?.username || '' }
      })
      ElMessage.success('修改成功')
    } else {
      await http.post('/api/v1/maintenance-tasks', payload, {
        params: { requester_username: session?.username || '' }
      })
      ElMessage.success('创建成功')
    }
    showForm.value = false
    fetchTasks()
  } finally {
    submitting.value = false
  }
}

async function viewTask(row) {
  const { data } = await http.get(`/api/v1/maintenance-tasks/${row.id}`, {
    params: { requester_username: session?.username || '' }
  })
  detail.value = data
  showDetail.value = true
}

function openAssignDialog(row) {
  assignTarget.value = row
  assignForm.assignees = row.assignees ? [...row.assignees] : []
  showAssignDialog.value = true
}

async function confirmAssign() {
  if (!assignForm.assignees.length) {
    ElMessage.warning('请至少选择一名指派人员')
    return
  }
  assigning.value = true
  try {
    await http.put(`/api/v1/maintenance-tasks/${assignTarget.value.id}/assign`, {
      assignees: assignForm.assignees
    }, { params: { requester_username: session?.username || '' } })
    ElMessage.success('任务已下发')
    showAssignDialog.value = false
    fetchTasks()
  } finally {
    assigning.value = false
  }
}

async function cancelTask(row) {
  await ElMessageBox.confirm(`确认取消任务「${row.title}」？`, '提示', { type: 'warning' })
  await http.put(`/api/v1/maintenance-tasks/${row.id}/cancel`, null, {
    params: { requester_username: session?.username || '' }
  })
  ElMessage.success('已取消')
  fetchTasks()
}

async function fetchTasks() {
  loading.value = true
  try {
    const { data } = await http.get('/api/v1/maintenance-tasks', {
      params: { requester_username: session?.username || '' }
    })
    tasks.value = data.items || []
  } finally {
    loading.value = false
  }
}

async function fetchNameOptions() {
  try {
    const { data } = await http.get('/api/v1/settings/tool-names/options')
    nameOptions.value = data.items || []
  } catch {}
}

async function fetchEmployees() {
  try {
    const { data } = await http.get('/api/v1/users', {
      params: { requester_username: session?.username || '', page_size: 100 }
    })
    employeeOptions.value = (data.items || []).filter(u => u.role !== 'admin').map(u => ({
      username: u.username,
      name: u.name
    }))
  } catch {}
}

function statusLabel(s) {
  return { draft: '草稿', assigned: '已下达', accepted: '已领取', completed: '已完成', cancelled: '已取消' }[s] || s
}
function statusTagType(s) {
  return { draft: 'info', assigned: 'warning', accepted: '', completed: 'success', cancelled: 'danger' }[s] || ''
}
function fmtTime(t) {
  if (!t) return '-'
  return t.replace('T', ' ').slice(0, 16)
}

onMounted(() => {
  fetchTasks()
  fetchNameOptions()
  fetchEmployees()
})
</script>

<style scoped>
.text-muted { color: var(--el-text-color-placeholder); }
.text-center { text-align: center; line-height: 32px; }
.tool-row { display: flex; align-items: center; margin-bottom: 6px; }
.detail-body { padding: 4px 0; }
.detail-row { margin-bottom: 12px; line-height: 1.6; }
.detail-row .label { color: var(--el-text-color-secondary); font-weight: 500; display: inline-block; min-width: 80px; }
.detail-section { margin-top: 16px; }
.detail-section .label { color: var(--el-text-color-secondary); font-weight: 500; margin-bottom: 4px; display: block; }
</style>
