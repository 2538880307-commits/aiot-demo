<template>
  <div class="page-shell">
    <section class="section-stack">
      <el-card shadow="never" class="surface-card">
        <el-form :model="filter" inline class="filter-bar">
          <el-form-item label="时间范围">
            <el-date-picker
              v-model="filter.dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              value-format="YYYY-MM-DD"
              :shortcuts="dateShortcuts"
              :disabled-date="(date) => date > new Date()"
            />
          </el-form-item>
          <el-form-item label="工具名称" class="type-filter-item">
            <el-select v-model="filter.toolNames" multiple placeholder="全部工具" clearable collapse-tags collapse-tags-tooltip style="min-width: 200px">
              <el-option v-for="t in nameOptions" :key="t" :label="t" :value="t" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onQueryTrend">查询趋势</el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <div class="overview-charts">
        <el-card shadow="never" class="surface-card">
          <div class="panel-head">
            <h3>工具库存分布</h3>
          </div>
          <div ref="pieChartRef" class="chart-box"></div>
        </el-card>

        <el-card shadow="never" class="surface-card">
          <div class="panel-head">
            <h3>工具数量变化趋势</h3>
          </div>
          <div ref="lineChartRef" class="chart-box"></div>
        </el-card>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { http } from '../../api/http'
import { getSession } from '../../auth/session'

const session = getSession()
const tools = ref([])
const trendData = reactive({ dates: [], series: [] })
const pieChartRef = ref(null)
const lineChartRef = ref(null)
let pieChartInstance = null
let lineChartInstance = null

const filter = reactive({
  dateRange: (() => {
    const end = new Date()
    const start = new Date()
    start.setDate(start.getDate() - 6)
    return [start, end]
  })(),
  toolNames: []
})

const dateShortcuts = [
  { text: '最近一月', value: () => {
    const end = new Date()
    const start = new Date()
    start.setMonth(start.getMonth() - 1)
    return [start, end]
  } },
  { text: '最近三月', value: () => {
    const end = new Date()
    const start = new Date()
    start.setMonth(start.getMonth() - 3)
    return [start, end]
  } },
  { text: '最近半年', value: () => {
    const end = new Date()
    const start = new Date()
    start.setMonth(start.getMonth() - 6)
    return [start, end]
  } }
]

const nameOptions = computed(() => [...new Set(tools.value.map((t) => t.tool_name).filter(Boolean))])

async function fetchTools() {
  try {
    const pageSize = 100
    let page = 1
    const all = []
    let hasMore = true
    while (hasMore) {
      const { data } = await http.get('/api/v1/tools', {
        params: {
          page,
          page_size: pageSize,
          requester_username: session?.username || ''
        }
      })
      const items = data.items || []
      all.push(...items)
      page += 1
      hasMore = items.length === pageSize
    }
    tools.value = all
    await nextTick()
    renderPieChart()
  } catch (e) {
    ElMessage.error('加载工具数据失败')
    console.error('fetchTools error', e)
  }
}

async function fetchTrend(params = {}) {
  try {
    const { data } = await http.get('/api/v1/tools/trend', { params })
    trendData.dates = data.dates || []
    trendData.series = data.series || []
    await nextTick()
    renderLineChart()
  } catch (e) {
    ElMessage.error('获取趋势数据失败')
    console.error('fetchTrend error', e)
  }
}

function buildTrendParams() {
  const p = {}
  if (filter.dateRange && filter.dateRange.length === 2) {
    p.start_date = filter.dateRange[0]
    p.end_date = filter.dateRange[1]
  }
  if (filter.toolNames.length > 0) {
    p.tool_names = filter.toolNames.join(',')
  }
  return p
}

function buildPieData() {
  return tools.value
    .filter((t) => Number(t.stock) > 0)
    .map((t) => ({ name: t.tool_name, value: Number(t.stock) || 0 }))
}

function renderPieChart() {
  if (!pieChartRef.value) return
  const data = buildPieData()
  if (!data.length) return

  if (pieChartInstance) pieChartInstance.dispose()
  pieChartInstance = echarts.init(pieChartRef.value)
  pieChartInstance.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} 件 ({d}%)' },
    legend: { bottom: 0, type: 'scroll' },
    series: [{
      type: 'pie',
      radius: ['40%', '72%'],
      center: ['50%', '45%'],
      label: { show: true, formatter: '{b}\n{d}%' },
      emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' } },
      data
    }]
  })
}

function renderLineChart() {
  if (!lineChartRef.value) return
  if (lineChartInstance) lineChartInstance.dispose()
  lineChartInstance = echarts.init(lineChartRef.value)

  const totalDays = trendData.dates.length
  // 标签间隔：天数少全显，天数多自动间隔
  let labelInterval = 0
  if (totalDays > 180) labelInterval = Math.ceil(totalDays / 12)
  else if (totalDays > 90) labelInterval = 6
  else if (totalDays > 60) labelInterval = 4
  else if (totalDays > 31) labelInterval = 2

  // 标签格式：≤31天显示月-日，>31天显示月-日但间隔显示
  const labelFormatter = (val) => val.slice(5)

  lineChartInstance.setOption({
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, type: 'scroll' },
    grid: { left: '3%', right: '4%', bottom: '18%', top: '8%', containLabel: true },
    xAxis: {
      type: 'category',
      data: trendData.dates,
      boundaryGap: false,
      axisLabel: {
        rotate: 45,
        formatter: labelFormatter,
        interval: labelInterval
      }
    },
    yAxis: { type: 'value', name: '工具数量', minInterval: 1 },
    series: trendData.series.map((s) => ({
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: true,
      symbol: totalDays > 60 ? 'none' : 'circle',
      symbolSize: 6
    }))
  })
}

function resizeCharts() {
  pieChartInstance?.resize()
  lineChartInstance?.resize()
}

async function onQueryTrend() {
  await fetchTrend(buildTrendParams())
}

onMounted(async () => {
  await Promise.all([
    fetchTools(),
    fetchTrend(buildTrendParams())
  ])
  window.addEventListener('resize', resizeCharts)
})

onUnmounted(() => {
  pieChartInstance?.dispose()
  lineChartInstance?.dispose()
  window.removeEventListener('resize', resizeCharts)
})
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.overview-charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.chart-box {
  width: 100%;
  height: 400px;
}

.chart-box > div {
  width: 100% !important;
}

@media (max-width: 1100px) {
  .overview-charts {
    grid-template-columns: 1fr;
  }
}

.type-filter-item .el-select {
  max-width: 300px;
}
</style>