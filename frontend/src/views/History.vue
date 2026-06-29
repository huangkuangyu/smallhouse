<template>
  <div class="flex-1 flex flex-col overflow-hidden">
    <!-- 顶部栏 -->
    <header class="h-16 bg-white shadow-sm px-6 flex items-center justify-between">
      <h1 class="text-xl font-semibold">历史对话记录</h1>
      <div class="flex items-center">
        <button class="text-gray-600 mr-4">
          <i class="fa fa-bell-o text-lg"></i>
        </button>
        <div class="flex items-center">
          <div class="w-8 h-8 bg-primary rounded-full flex items-center justify-center text-white mr-2">
            <i class="fa fa-user"></i>
          </div>
          <span class="text-gray-700">管理员</span>
        </div>
      </div>
    </header>

    <!-- 内容区 -->
    <main class="flex-1 overflow-auto p-6">
      <div class="bg-white rounded-xl p-4 card-shadow mb-6">
        <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
          <el-input v-model="searchForm.keyword" placeholder="搜索对话标题/关键词" prefix-icon="Search" @keyup.enter="getList" />
          <el-select v-model="searchForm.sceneId" placeholder="所有场景" clearable>
            <el-option label="技术面试" :value="1" />
            <el-option label="HR面试" :value="2" />
            <el-option label="商务洽谈" :value="3" />
          </el-select>
          <el-select v-model="searchForm.score" placeholder="所有评分" clearable>
            <el-option label="90分以上" :value="90" />
            <el-option label="80-90分" :value="80" />
            <el-option label="70-80分" :value="70" />
            <el-option label="60-70分" :value="60" />
            <el-option label="60分以下" :value="0" />
          </el-select>
          <div class="flex gap-2">
            <el-button type="primary" @click="getList" :loading="loading">
              <i class="fa fa-search mr-1"></i> 搜索
            </el-button>
            <el-button @click="resetSearch">
              <i class="fa fa-refresh mr-1"></i> 重置
            </el-button>
          </div>
        </div>
      </div>

      <div class="bg-white rounded-xl card-shadow overflow-hidden">
        <el-table :data="list" style="width: 100%" v-loading="loading" empty-text="暂无对话记录">
          <el-table-column prop="title" label="对话标题" min-width="200">
            <template #default="{ row }">
              <div class="flex items-center">
                <i class="fa fa-file-text-o mr-3" :class="sceneClass(row.scene_id)"></i>
                <span class="font-medium">{{ row.title }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="scene_id" label="场景" width="120">
            <template #default="{ row }">
              <el-tag :type="row.scene_id === 1 ? 'primary' : row.scene_id === 2 ? 'warning' : 'success'" size="small">
                {{ row.scene_name }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="duration" label="时长" width="100" />
          <el-table-column prop="total_score" label="综合评分" width="120">
            <template #default="{ row }">
              <el-tag :type="row.total_score >= 80 ? 'success' : row.total_score >= 60 ? 'warning' : 'danger'" size="small" v-if="row.total_score !== null && row.total_score !== undefined">
                {{ row.total_score }}分
              </el-tag>
              <span class="text-gray-400" v-else>未评分</span>
            </template>
          </el-table-column>
          <el-table-column prop="create_time" label="创建时间" width="180">
            <template #default="{ row }">{{ formatDate(row.create_time) }}</template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
                {{ row.status === 1 ? '已完成' : '进行中' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="260">
            <template #default="{ row }">
              <el-button type="primary" size="small" @click="goToReport(row.id)" :disabled="row.status !== 1">查看报告</el-button>
              <el-button type="default" size="small" @click="continueConversation(row)" v-if="row.status !== 1">继续对话</el-button>
              <el-button type="danger" size="small" @click="deleteRecord(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="p-4 border-t border-gray-200 flex justify-between items-center">
          <div class="text-sm text-gray-600">共 {{ pagination.total }} 条记录，第 {{ pagination.page }} / {{ totalPages }} 页</div>
          <el-pagination
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 50, 100]"
            :total="pagination.total"
            layout="prev, pager, next, sizes, jumper"
            @size-change="getList"
            @current-change="getList"
          />
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../utils/request'

const router = useRouter()
const list = ref([])
const loading = ref(false)
const searchForm = ref({ keyword: '', sceneId: '', score: '' })
const pagination = ref({ page: 1, pageSize: 10, total: 0 })
const totalPages = computed(() => Math.max(1, Math.ceil(pagination.value.total / pagination.value.pageSize)))

onMounted(() => getList())

const sceneClass = (sceneId) => ({
  'text-primary': sceneId === 1,
  'text-warning': sceneId === 2,
  'text-success': sceneId === 3
})

const getList = async () => {
  loading.value = true
  try {
    const res = await request.get('/conversations', {
      params: {
        keyword: searchForm.value.keyword,
        sceneId: searchForm.value.sceneId || undefined,
        score: searchForm.value.score === '' ? undefined : searchForm.value.score,
        page: pagination.value.page,
        pageSize: pagination.value.pageSize
      }
    })
    if (res.code === 200) {
      list.value = res.data.list || []
      pagination.value.total = res.data.total || 0
    } else {
      ElMessage.error(res.msg || '获取历史记录失败')
    }
  } catch (e) {
    ElMessage.error('获取历史记录失败')
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchForm.value = { keyword: '', sceneId: '', score: '' }
  pagination.value.page = 1
  getList()
}

const goToReport = (id) => router.push(`/report/${id}`)
const continueConversation = (row) => router.push(`/conversation/${row.id}`)

const deleteRecord = (row) => {
  ElMessageBox.confirm(`确定要删除对话记录【${row.title}】吗？删除后无法恢复。`, '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    const res = await request.delete(`/conversations/${row.id}`)
    if (res.code === 200) {
      ElMessage.success('删除成功')
      getList()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  }).catch(() => {})
}

const formatDate = (dateStr) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr.replace(/-/g, '/'))
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  }).replace(/\//g, '-')
}
</script>
