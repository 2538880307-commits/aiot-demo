<template>
  <div class="page-shell">
    <section class="section-stack">
      <div class="stats-grid">
        <article class="stat-card">
          <div class="stat-label">识别阶段</div>
          <div class="stat-value">{{ readyPhaseText }}</div>
        </article>
        <article class="stat-card">
          <div class="stat-label">前图模型状态</div>
          <div class="stat-value" :class="{ success: beforeResult.ready }">{{ beforeResult.ready ? '已就绪' : '待识别' }}</div>
        </article>
        <article class="stat-card">
          <div class="stat-label">后图模型状态</div>
          <div class="stat-value" :class="{ success: afterResult.ready }">{{ afterResult.ready ? '已就绪' : '待识别' }}</div>
        </article>
        <article class="stat-card">
          <div class="stat-label">结论状态</div>
          <div class="stat-value" :class="summaryStateClass">{{ summaryStateText }}</div>
        </article>
      </div>

      <div class="compare-grid">
        <el-card shadow="never" class="surface-card panel-card">
          <div class="panel-head">
          <div>
            <h3>检修前拍照记录</h3>
          </div>
        </div>

          <el-upload
            class="image-uploader"
            drag
            :show-file-list="false"
            :auto-upload="false"
            :on-change="(uploadFile) => handleUploadChange(uploadFile, 'before')"
            accept="image/png,image/jpg,image/jpeg"
          >
            <img v-if="beforeImage.url" :src="beforeImage.url" class="preview-image" alt="before" />
            <template v-else>
              <el-icon class="upload-icon"><UploadFilled /></el-icon>
              <div class="upload-text">上传检修前图片</div>
              <div class="upload-tip">支持 png / jpg / jpeg，大小不超过 10MB</div>
            </template>
          </el-upload>

          <div class="toolbar-row action-bar">
            <el-button
              type="primary"
              :disabled="!beforeImage.file || loading.before"
              :loading="loading.before"
              @click="runDetection('before')"
            >
              识别检修前图片
            </el-button>
            <el-button @click="clearImage('before')">清空</el-button>
          </div>

          <el-descriptions :column="1" border class="result-box">
            <el-descriptions-item label="模型状态">{{ beforeResult.ready ? '已就绪' : '未就绪' }}</el-descriptions-item>
            <el-descriptions-item label="识别结果">{{ beforeResult.total_count }}</el-descriptions-item>
            <el-descriptions-item label="提示信息">{{ beforeResult.message || '尚未识别' }}</el-descriptions-item>
          </el-descriptions>

          <div class="class-box">
            <div class="class-title">分类统计（检修前）</div>
            <el-empty v-if="!beforeClassRows.length" description="暂无分类数据" :image-size="60" />
            <el-table v-else :data="beforeClassRows" size="small">
              <el-table-column prop="label" label="工具类型" min-width="120">
                <template #default="{ row }">
                  <span :class="{ 'diff-red': row.diff !== 0 }">{{ row.label }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="count" label="数量" width="90" align="center">
                <template #default="{ row }">
                  <span :class="{ 'diff-red': row.diff !== 0 }">{{ row.count }}</span>
                </template>
              </el-table-column>
              <el-table-column label="对比" min-width="120">
                <template #default="{ row }">
                  <span v-if="row.diff > 0" class="diff-red">检修后少 {{ row.diff }}</span>
                  <span v-else-if="row.diff < 0" class="diff-red">检修后多 {{ Math.abs(row.diff) }}</span>
                  <span v-else>一致</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-card>

        <el-card shadow="never" class="surface-card panel-card">
          <div class="panel-head">
          <div>
            <h3>检修后拍照记录</h3>
          </div>
        </div>

          <el-upload
            class="image-uploader"
            drag
            :show-file-list="false"
            :auto-upload="false"
            :on-change="(uploadFile) => handleUploadChange(uploadFile, 'after')"
            accept="image/png,image/jpg,image/jpeg"
          >
            <img v-if="afterImage.url" :src="afterImage.url" class="preview-image" alt="after" />
            <template v-else>
              <el-icon class="upload-icon"><UploadFilled /></el-icon>
              <div class="upload-text">上传检修后图片</div>
              <div class="upload-tip">支持 png / jpg / jpeg，大小不超过 10MB</div>
            </template>
          </el-upload>

          <div class="toolbar-row action-bar">
            <el-button
              type="primary"
              :disabled="!afterImage.file || loading.after"
              :loading="loading.after"
              @click="runDetection('after')"
            >
              识别检修后图片
            </el-button>
            <el-button @click="clearImage('after')">清空</el-button>
          </div>

          <el-descriptions :column="1" border class="result-box">
            <el-descriptions-item label="模型状态">{{ afterResult.ready ? '已就绪' : '未就绪' }}</el-descriptions-item>
            <el-descriptions-item label="识别结果">{{ afterResult.total_count }}</el-descriptions-item>
            <el-descriptions-item label="提示信息">{{ afterResult.message || '尚未识别' }}</el-descriptions-item>
          </el-descriptions>

          <div class="class-box">
            <div class="class-title">分类统计（检修后）</div>
            <el-empty v-if="!afterClassRows.length" description="暂无分类数据" :image-size="60" />
            <el-table v-else :data="afterClassRows" size="small">
              <el-table-column prop="label" label="工具类型" min-width="120">
                <template #default="{ row }">
                  <span :class="{ 'diff-red': row.diff !== 0 }">{{ row.label }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="count" label="数量" width="90" align="center">
                <template #default="{ row }">
                  <span :class="{ 'diff-red': row.diff !== 0 }">{{ row.count }}</span>
                </template>
              </el-table-column>
              <el-table-column label="对比" min-width="120">
                <template #default="{ row }">
                  <span v-if="row.diff > 0" class="diff-red">检修后少 {{ row.diff }}</span>
                  <span v-else-if="row.diff < 0" class="diff-red">检修后多 {{ Math.abs(row.diff) }}</span>
                  <span v-else>一致</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-card>
      </div>

      <el-card shadow="never" class="surface-card summary-card">
        <div class="panel-head">
          <div>
            <h3>前后对比结论</h3>
          </div>
        </div>

        <div class="summary-row">
          <div class="summary-item">检修前工具数量：<strong>{{ beforeResult.total_count }}</strong></div>
          <div class="summary-item">检修后工具数量：<strong>{{ afterResult.total_count }}</strong></div>
        </div>

        <el-alert :title="comparison.title" :description="comparison.desc" :type="comparison.type" :closable="false" show-icon />

        <div class="summary-actions">
          <el-button
            type="success"
            :disabled="!beforeImage.file || !afterImage.file || loading.before || loading.after"
            :loading="loading.before || loading.after"
            @click="runBothDetection"
          >
            一键识别并比较
          </el-button>
        </div>
      </el-card>

      <el-card shadow="never" class="surface-card summary-card">
        <div class="panel-head">
          <div>
            <h3>分类差异明细</h3>
          </div>
        </div>
        <el-empty v-if="!diffRows.length" description="请先完成前后两张图片识别" :image-size="60" />
        <el-table v-else :data="diffRows">
          <el-table-column prop="label" label="工具类型" min-width="140" />
          <el-table-column prop="before" label="检修前" width="110" align="center" />
          <el-table-column prop="after" label="检修后" width="110" align="center" />
          <el-table-column label="变化" min-width="180">
            <template #default="{ row }">
              <span v-if="row.delta > 0" class="diff-red">缺失 {{ row.delta }}（检修后更少）</span>
              <span v-else-if="row.delta < 0" class="diff-red">新增 {{ Math.abs(row.delta) }}（检修后更多）</span>
              <span v-else>一致</span>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card v-if="isAdmin" shadow="never" class="surface-card">
        <div class="table-header">
          <div>
            <h3>工具识别日志（最近 20 条）</h3>
          </div>
        </div>

        <el-table :data="recognitionLogs" :loading="logLoading">
          <el-table-column prop="timestamp" label="时间" min-width="180" />
          <el-table-column prop="action" label="动作" width="110" />
          <el-table-column prop="actor" label="操作人" width="100" />
          <el-table-column prop="target" label="图片" min-width="160" />
          <el-table-column label="详情" min-width="260">
            <template #default="{ row }">
              <span class="json-text">{{ JSON.stringify(row.detail_json || {}) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { http } from '../../api/http'
import { getSession } from '../../auth/session'

const session = getSession()
const isAdmin = computed(() => session?.roleKey === 'admin' || session?.username === 'admin')

const beforeImage = reactive({ file: null, url: '' })
const afterImage = reactive({ file: null, url: '' })

const loading = reactive({ before: false, after: false })
const recognitionLogs = ref([])
const logLoading = ref(false)

const beforeResult = reactive({
  ready: false,
  message: '',
  total_count: 0,
  by_class: {},
  detections: []
})

const afterResult = reactive({
  ready: false,
  message: '',
  total_count: 0,
  by_class: {},
  detections: []
})

const beforeMap = computed(() => beforeResult.by_class || {})
const afterMap = computed(() => afterResult.by_class || {})

const allLabels = computed(() => {
  const set = new Set([...Object.keys(beforeMap.value), ...Object.keys(afterMap.value)])
  return Array.from(set)
})

const diffRows = computed(() => {
  if (!allLabels.value.length) return []
  return allLabels.value
    .map((label) => {
      const before = Number(beforeMap.value[label] || 0)
      const after = Number(afterMap.value[label] || 0)
      return { label, before, after, delta: before - after }
    })
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
})

const beforeClassRows = computed(() => {
  return Object.entries(beforeMap.value).map(([label, count]) => {
    const diff = Number(count) - Number(afterMap.value[label] || 0)
    return { label, count, diff }
  })
})

const afterClassRows = computed(() => {
  return Object.entries(afterMap.value).map(([label, count]) => {
    const diff = Number(beforeMap.value[label] || 0) - Number(count)
    return { label, count, diff }
  })
})

const differenceValue = computed(() => beforeResult.total_count - afterResult.total_count)
const readyPhaseText = computed(() => {
  if (loading.before || loading.after) return '识别中'
  if (beforeResult.ready && afterResult.ready) return '已完成'
  if (beforeImage.file || afterImage.file) return '待提交'
  return '待上传'
})

const summaryStateText = computed(() => {
  if (!beforeImage.file || !afterImage.file) return '待对比'
  if (differenceValue.value > 0) return '有缺失'
  if (differenceValue.value < 0) return '有新增'
  return '一致'
})

const summaryStateClass = computed(() => {
  if (!beforeImage.file || !afterImage.file) return ''
  if (differenceValue.value > 0) return 'danger'
  if (differenceValue.value < 0) return ''
  return 'success'
})

const comparison = computed(() => {
  if (!beforeResult.ready && !afterResult.ready) {
    return {
      type: 'info',
      title: '请先上传并识别检修前后图片',
      desc: '两侧都识别完成后，系统将自动判断是否缺失工具。'
    }
  }

  if (!beforeResult.ready || !afterResult.ready) {
    return {
      type: 'info',
      title: '请先完成检修前和检修后图片识别',
      desc: '两侧都识别完成后，系统将自动判断是否缺失工具。'
    }
  }

  const diff = beforeResult.total_count - afterResult.total_count
  if (diff > 0) {
    return {
      type: 'error',
      title: `发现工具缺失：少 ${diff} 件`,
      desc: '检修后识别数量少于检修前，请立即复核并确认工具去向。'
    }
  }
  if (diff === 0) {
    return {
      type: 'success',
      title: '工具数量一致，未发现缺失',
      desc: '检修前后识别数量相同。'
    }
  }
  return {
    type: 'warning',
    title: `检修后数量多出 ${Math.abs(diff)} 件`,
    desc: '请确认是否新增了工具或识别产生误差。'
  }
})

const handleUploadChange = (uploadFile, phase) => {
  const file = uploadFile?.raw || uploadFile
  if (!file) return

  const isAllowed = ['image/png', 'image/jpg', 'image/jpeg'].includes(file.type)
  const isLt10M = file.size / 1024 / 1024 < 10

  if (!isAllowed) {
    ElMessage.error('仅支持 png/jpg/jpeg 格式')
    return
  }
  if (!isLt10M) {
    ElMessage.error('图片大小不能超过 10MB')
    return
  }

  const target = phase === 'before' ? beforeImage : afterImage
  if (target.url) URL.revokeObjectURL(target.url)
  target.file = file
  target.url = URL.createObjectURL(file)

  const targetResult = phase === 'before' ? beforeResult : afterResult
  targetResult.ready = false
  targetResult.message = ''
  targetResult.total_count = 0
  targetResult.by_class = {}
  targetResult.detections = []

  ElMessage.success(phase === 'before' ? '已选择检修前图片' : '已选择检修后图片')
}

const clearImage = (phase) => {
  const target = phase === 'before' ? beforeImage : afterImage
  const targetResult = phase === 'before' ? beforeResult : afterResult

  if (target.url) URL.revokeObjectURL(target.url)
  target.file = null
  target.url = ''

  targetResult.ready = false
  targetResult.message = ''
  targetResult.total_count = 0
  targetResult.by_class = {}
  targetResult.detections = []
}

const fetchRecognitionLogs = async () => {
  if (!isAdmin.value) return
  logLoading.value = true
  try {
    const { data } = await http.get('/api/v1/settings/operation-logs', {
      params: {
        requester_username: session.username,
        module: '工具识别',
        page: 1,
        page_size: 20
      }
    })
    recognitionLogs.value = (data.items || []).map((item) => ({
      ...item,
      timestamp: formatShanghaiTime(item.timestamp)
    }))
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '加载工具识别日志失败')
  } finally {
    logLoading.value = false
  }
}

const formatShanghaiTime = (value) => {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  }).format(date)
}

const runDetection = async (phase) => {
  const target = phase === 'before' ? beforeImage : afterImage
  const targetResult = phase === 'before' ? beforeResult : afterResult
  const loadingKey = phase === 'before' ? 'before' : 'after'

  if (!target.file) {
    ElMessage.warning(phase === 'before' ? '请先上传检修前图片' : '请先上传检修后图片')
    return
  }

  loading[loadingKey] = true
  try {
    const formData = new FormData()
    formData.append('image', target.file)

    const { data } = await http.post('/api/v1/tool-count/detect', formData, {
      params: { requester_username: session?.username || 'system' },
      headers: { 'Content-Type': 'multipart/form-data' }
    })

    targetResult.ready = !!data.ready
    targetResult.message = data.message || ''
    targetResult.total_count = data.total_count || 0
    targetResult.by_class = data.by_class || {}
    targetResult.detections = data.detections || []

    if (!data.ready) {
      ElMessage.info(data.message || '模型暂未就绪')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '识别请求失败')
  } finally {
    loading[loadingKey] = false
    if (isAdmin.value) {
      await fetchRecognitionLogs()
    }
  }
}

const runBothDetection = async () => {
  await runDetection('before')
  await runDetection('after')
}

onMounted(async () => {
  if (isAdmin.value) {
    await fetchRecognitionLogs()
  }
})
</script>

<style scoped>
.intro-card {
  padding-top: 2px;
}

.compare-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.panel-card {
  min-width: 0;
}

.image-uploader {
  width: 100%;
}

.image-uploader :deep(.el-upload-dragger) {
  width: 100%;
  min-height: 280px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  overflow: hidden;
}

.upload-icon {
  font-size: 42px;
  color: #0f8f95;
}

.upload-text {
  font-size: 18px;
  font-weight: 700;
  color: #163148;
}

.upload-tip {
  color: #75859a;
  font-size: 13px;
}

.preview-image {
  max-width: 100%;
  max-height: 240px;
  object-fit: contain;
}

.action-bar {
  margin-top: 14px;
}

.result-box,
.class-box {
  margin-top: 16px;
}

.class-title {
  margin-bottom: 10px;
  color: #223348;
  font-weight: 700;
}

.summary-card {
  margin-top: 0;
}

.summary-row {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  margin-bottom: 16px;
  color: #32485f;
}

.summary-item {
  padding: 12px 16px;
  border-radius: 16px;
  background: rgba(15, 143, 149, 0.08);
}

.summary-item strong {
  color: #102033;
}

.summary-actions {
  margin-top: 16px;
}

.diff-red {
  color: #c75258;
  font-weight: 700;
}

@media (max-width: 1080px) {
  .compare-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .summary-row {
    flex-direction: column;
    gap: 10px;
  }
}
</style>
