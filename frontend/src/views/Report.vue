<template>
  <div class="flex-1 flex flex-col overflow-hidden" v-loading="loading">
    <!-- 顶部栏 -->
    <header class="h-16 bg-white shadow-sm px-6 flex items-center justify-between">
      <div class="flex items-center">
        <el-button @click="$router.back()" type="default" class="mr-4" circle>
          <i class="fa fa-arrow-left"></i>
        </el-button>
        <h1 class="text-xl font-semibold">评估报告：{{ report.title }}</h1>
      </div>
      <div class="flex items-center gap-3">
        <el-button @click="printReport">
          <i class="fa fa-print mr-1"></i> 打印
        </el-button>
        <el-button type="primary" @click="exportReport">
          <i class="fa fa-download mr-1"></i> 导出文本
        </el-button>
      </div>
    </header>

    <!-- 内容区 -->
    <main class="flex-1 overflow-auto p-6">
      <div class="max-w-5xl mx-auto" v-if="reportLoaded">
        <!-- 报告头部 -->
        <div class="bg-white rounded-xl p-8 card-shadow mb-6">
          <div class="flex flex-col md:flex-row items-center md:items-start gap-8">
            <div class="flex-shrink-0">
              <div class="w-36 h-36 rounded-full flex items-center justify-center" :style="{ background: `conic-gradient(#00B42A ${report.total_score}%, #E5E7EB 0)` }">
                <div class="w-28 h-28 rounded-full bg-white flex flex-col items-center justify-center">
                  <span class="text-4xl font-bold text-success">{{ report.total_score }}</span>
                  <span class="text-sm text-gray-500">综合评分</span>
                </div>
              </div>
              <div class="text-center mt-4">
                <el-tag :type="report.total_score >= 80 ? 'success' : report.total_score >= 60 ? 'warning' : 'danger'" size="large">
                  {{ report.total_score >= 80 ? '强烈推荐' : report.total_score >= 60 ? '一般推荐' : '不推荐' }}
                </el-tag>
              </div>
            </div>

            <div class="flex-1 w-full">
              <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                <div>
                  <p class="text-sm text-gray-500 mb-1">对话标题</p>
                  <p class="font-medium">{{ report.title }}</p>
                </div>
                <div>
                  <p class="text-sm text-gray-500 mb-1">场景</p>
                  <p class="font-medium">{{ report.scene_name }}</p>
                </div>
                <div>
                  <p class="text-sm text-gray-500 mb-1">报告时间</p>
                  <p class="font-medium">{{ formatDate(report.create_time) }}</p>
                </div>
                <div>
                  <p class="text-sm text-gray-500 mb-1">对话时长</p>
                  <p class="font-medium">{{ report.duration || '00:00' }}</p>
                </div>
              </div>
              <div class="h-64">
                <canvas id="radarChart"></canvas>
              </div>
            </div>
          </div>
        </div>

        <!-- 维度得分详情 -->
        <div class="bg-white rounded-xl p-6 card-shadow mb-6">
          <h2 class="text-lg font-bold mb-4">能力维度详情</h2>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div class="border border-gray-200 rounded-lg p-4" v-for="(score, key) in report.dimension_scores" :key="key">
              <div class="flex justify-between items-center mb-2">
                <span class="font-medium">{{ getDimensionName(key) }}</span>
                <span class="text-success font-bold">{{ score }}分</span>
              </div>
              <div class="w-full bg-gray-200 rounded-full h-2 mb-3">
                <div class="bg-success h-2 rounded-full" :style="{ width: score + '%' }"></div>
              </div>
              <p class="text-sm text-gray-600">{{ getDimensionDesc(key, score) }}</p>
            </div>
          </div>
        </div>

        <!-- 优缺点总结 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
          <div class="bg-white rounded-xl p-6 card-shadow">
            <h2 class="text-lg font-bold mb-4 flex items-center">
              <i class="fa fa-thumbs-up text-success mr-2"></i>
              核心优势
            </h2>
            <ul class="space-y-3" v-if="report.advantages.length > 0">
              <li class="flex items-start gap-3" v-for="(item, index) in report.advantages" :key="index">
                <i class="fa fa-check-circle text-success mt-1 flex-shrink-0"></i>
                <p class="text-gray-700">{{ item }}</p>
              </li>
            </ul>
            <p class="text-gray-500" v-else>暂无明显优势，建议继续补充对话样本。</p>
          </div>

          <div class="bg-white rounded-xl p-6 card-shadow">
            <h2 class="text-lg font-bold mb-4 flex items-center">
              <i class="fa fa-exclamation-triangle text-warning mr-2"></i>
              风险点提示
            </h2>
            <ul class="space-y-3" v-if="report.risks.length > 0">
              <li class="flex items-start gap-3" v-for="(item, index) in report.risks" :key="index">
                <i class="fa fa-exclamation-circle text-warning mt-1 flex-shrink-0"></i>
                <p class="text-gray-700">{{ item }}</p>
              </li>
            </ul>
            <p class="text-gray-500 text-center py-4" v-else>暂无风险点</p>
          </div>
        </div>

        <!-- 待跟进问题 -->
        <div class="bg-white rounded-xl p-6 card-shadow mb-6" v-if="report.follow_up.length > 0">
          <h2 class="text-lg font-bold mb-4 flex items-center">
            <i class="fa fa-list-alt text-primary mr-2"></i>
            待跟进问题
          </h2>
          <div class="space-y-3">
            <div class="flex items-start gap-3 p-3 bg-gray-50 rounded-lg" v-for="(item, index) in report.follow_up" :key="index">
              <span class="w-6 h-6 bg-primary rounded-full text-white flex items-center justify-center text-xs flex-shrink-0">{{ index + 1 }}</span>
              <div>
                <p class="font-medium">{{ item.title || item }}</p>
                <p class="text-sm text-gray-500 mt-1" v-if="item.desc">{{ item.desc }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 总结建议 -->
        <div class="bg-white rounded-xl p-6 card-shadow mb-6">
          <h2 class="text-lg font-bold mb-4 flex items-center">
            <i class="fa fa-lightbulb-o text-warning mr-2"></i>
            最终建议
          </h2>
          <p class="text-gray-700 leading-relaxed">{{ report.suggestion }}</p>
          <div class="mt-4 pt-4 border-t border-gray-200">
            <p class="text-sm text-gray-500">
              <i class="fa fa-user mr-1"></i>
              面试官：{{ report.interviewer || '系统自动生成' }} · {{ formatDate(report.create_time) }}
            </p>
          </div>
        </div>

        <!-- 对话记录 -->
        <div class="bg-white rounded-xl p-6 card-shadow" v-if="report.messages && report.messages.length">
          <h2 class="text-lg font-bold mb-4 flex items-center">
            <i class="fa fa-comments-o text-primary mr-2"></i>
            对话记录
          </h2>
          <div class="space-y-3">
            <div class="p-3 rounded-lg" :class="msg.speaker === 1 ? 'bg-warning/5' : 'bg-primary/5'" v-for="(msg, index) in report.messages" :key="index">
              <div class="text-xs text-gray-500 mb-1">{{ msg.speaker === 1 ? '对方' : '我' }} · {{ formatDate(msg.timestamp) }}</div>
              <div class="text-gray-700">{{ msg.content }}</div>
            </div>
          </div>
        </div>
      </div>

      <div class="bg-white rounded-xl p-10 text-center text-gray-500" v-else-if="!loading">
        报告暂不可用
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Chart, registerables } from 'chart.js'
import request from '../utils/request'

Chart.register(...registerables)

const route = useRoute()
const reportId = route.params.id
const loading = ref(false)
const reportLoaded = ref(false)
const chartInstance = ref(null)
const report = ref({
  title: '',
  scene_name: '',
  total_score: 0,
  dimension_scores: {},
  advantages: [],
  risks: [],
  follow_up: [],
  suggestion: '',
  create_time: '',
  duration: '00:00',
  interviewer: '系统自动生成',
  messages: []
})

onMounted(() => loadReport())

const loadReport = async () => {
  loading.value = true
  try {
    let res = await request.get(`/reports/${reportId}`)
    if (res.code === 404) {
      res = await request.post(`/reports/${reportId}/generate`)
    }
    if (res.code === 200) {
      report.value = {
        ...report.value,
        ...res.data,
        advantages: Array.isArray(res.data.advantages) ? res.data.advantages : [],
        risks: Array.isArray(res.data.risks) ? res.data.risks : [],
        follow_up: Array.isArray(res.data.follow_up) ? res.data.follow_up : [],
        dimension_scores: res.data.dimension_scores || {}
      }
      reportLoaded.value = true
      await nextTick()
      initRadarChart()
    } else {
      ElMessage.error(res.msg || '获取报告失败')
    }
  } catch (e) {
    ElMessage.error('获取报告失败')
  } finally {
    loading.value = false
  }
}

const initRadarChart = () => {
  const ctx = document.getElementById('radarChart')
  if (!ctx) return
  if (chartInstance.value) chartInstance.value.destroy()
  const keys = Object.keys(report.value.dimension_scores || {})
  const labels = keys.map(getDimensionName)
  const data = keys.map(key => report.value.dimension_scores[key])
  chartInstance.value = new Chart(ctx.getContext('2d'), {
    type: 'radar',
    data: {
      labels,
      datasets: [{
        label: '得分',
        data,
        backgroundColor: 'rgba(22, 93, 255, 0.2)',
        borderColor: 'rgba(22, 93, 255, 0.8)',
        pointBackgroundColor: 'rgba(22, 93, 255, 1)',
        pointBorderColor: '#fff',
        pointHoverBackgroundColor: '#fff',
        pointHoverBorderColor: 'rgba(22, 93, 255, 1)'
      }]
    },
    options: {
      scales: {
        r: {
          suggestedMin: 0,
          suggestedMax: 100
        }
      }
    }
  })
}

const getDimensionName = (key) => {
  const map = {
    technical: '技术能力',
    communication: '沟通表达',
    logic: '逻辑思维',
    learning: '学习能力',
    stability: '稳定性',
    demand_match: '需求匹配',
    cooperation_intent: '合作意向',
    character: '性格匹配'
  }
  return map[key] || key
}

const getDimensionDesc = (key, score) => {
  if (score >= 80) return '该能力优秀，超出场景要求'
  if (score >= 70) return '该能力良好，符合场景要求'
  if (score >= 60) return '该能力合格，仍需继续验证'
  return '该能力不足，建议重点追问或谨慎推进'
}

const formatDate = (dateStr) => {
  if (!dateStr) return '-'
  const date = new Date(String(dateStr).replace(/-/g, '/'))
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  }).replace(/\//g, '-')
}

const printReport = () => window.print()

const exportReport = () => {
  const lines = [
    `评估报告：${report.value.title}`,
    `场景：${report.value.scene_name}`,
    `综合评分：${report.value.total_score}`,
    '',
    '核心优势：',
    ...report.value.advantages.map((item, index) => `${index + 1}. ${item}`),
    '',
    '风险点：',
    ...report.value.risks.map((item, index) => `${index + 1}. ${item}`),
    '',
    `最终建议：${report.value.suggestion}`
  ]
  const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${report.value.title || '评估报告'}.txt`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}
</script>
