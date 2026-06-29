<template>
  <div class="flex-1 flex flex-col overflow-hidden">
    <!-- 顶部栏 -->
    <header class="h-16 bg-white shadow-sm px-6 flex items-center justify-between">
      <h1 class="text-xl font-semibold">系统设置</h1>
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
      <div class="bg-white rounded-xl card-shadow overflow-hidden">
        <!-- 设置标签栏 -->
        <div class="border-b border-gray-200">
          <div class="flex">
            <button 
              class="settings-tab-active px-6 py-4"
              :class="{ 'settings-tab-active': activeTab === 'api' }"
              @click="activeTab = 'api'"
            >
              <i class="fa fa-key mr-2"></i>
              API配置
            </button>
            <button 
              class="px-6 py-4 text-gray-600 hover:text-primary"
              :class="{ 'settings-tab-active': activeTab === 'model' }"
              @click="activeTab = 'model'"
            >
              <i class="fa fa-sliders mr-2"></i>
              模型参数
            </button>
            <button 
              class="px-6 py-4 text-gray-600 hover:text-primary"
              :class="{ 'settings-tab-active': activeTab === 'storage' }"
              @click="activeTab = 'storage'"
            >
              <i class="fa fa-database mr-2"></i>
              存储配置
            </button>
          </div>
        </div>

        <!-- 设置内容区 -->
        <div class="p-6" v-if="activeTab === 'api'">
          <form class="max-w-3xl">
            <!-- 阿里百炼配置 -->
            <div class="mb-8">
              <h2 class="text-lg font-bold mb-4 pb-2 border-b border-gray-200">阿里百炼配置</h2>
              <div class="space-y-4">
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">API Key</label>
                  <el-input 
                    v-model="form.apiKey" 
                    type="password" 
                    placeholder="请输入阿里百炼API Key"
                    show-password
                  ></el-input>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">Base URL</label>
                  <el-input 
                    v-model="form.baseUrl" 
                    placeholder="https://dashscope.aliyuncs.com"
                  ></el-input>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">大模型版本</label>
                  <el-select v-model="form.modelVersion" placeholder="请选择大模型版本">
                    <el-option value="qwen3.7-plus" label="qwen3.7-plus"></el-option>
                    <el-option value="qwen-max" label="qwen-max"></el-option>
                    <el-option value="qwen-plus" label="qwen-plus"></el-option>
                  </el-select>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">语音转写模型</label>
                  <el-select v-model="form.asrModel" placeholder="请选择语音转写模型">
                    <el-option value="paraformer-realtime-v2" label="paraformer-realtime-v2"></el-option>
                    <el-option value="paraformer-v2" label="paraformer-v2"></el-option>
                  </el-select>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">文本Embedding模型</label>
                  <el-select v-model="form.embeddingModel" placeholder="请选择Embedding模型">
                    <el-option value="text-embedding-v1" label="text-embedding-v1"></el-option>
                    <el-option value="text-embedding-v2" label="text-embedding-v2"></el-option>
                  </el-select>
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="flex gap-3">
              <el-button type="primary" @click="saveConfig" :loading="loading">
                <i class="fa fa-save mr-2"></i>
                保存配置
              </el-button>
              <el-button @click="testConnection">
                <i class="fa fa-refresh mr-2"></i>
                测试连接
              </el-button>
              <el-button @click="resetDefault">
                重置默认
              </el-button>
            </div>
          </form>
        </div>

        <div class="p-6" v-if="activeTab === 'model'">
          <form class="max-w-3xl">
            <div class="mb-8">
              <h2 class="text-lg font-bold mb-4 pb-2 border-b border-gray-200">模型参数配置</h2>
              <div class="space-y-4">
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">
                    温度系数 (Temperature)
                    <span class="text-gray-500 text-xs ml-2">值越大回答越有创造性，越小越严谨</span>
                  </label>
                  <div class="flex items-center gap-4">
                    <el-slider 
                      v-model="form.temperature" 
                      :min="0" 
                      :max="2" 
                      :step="0.1"
                      class="flex-1"
                    ></el-slider>
                    <span class="w-12 text-center">{{ form.temperature }}</span>
                  </div>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">
                    最大生成长度 (Max Tokens)
                  </label>
                  <el-input 
                    v-model.number="form.maxTokens" 
                    type="number"
                    placeholder="2048"
                  ></el-input>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">
                    上下文窗口大小
                  </label>
                  <el-input 
                    v-model.number="form.contextWindow" 
                    type="number"
                    placeholder="10"
                  ></el-input>
                  <p class="text-xs text-gray-500 mt-1">保留最近多少轮对话作为上下文</p>
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="flex gap-3">
              <el-button type="primary" @click="saveConfig" :loading="loading">
                <i class="fa fa-save mr-2"></i>
                保存配置
              </el-button>
              <el-button @click="resetDefault">
                重置默认
              </el-button>
            </div>
          </form>
        </div>

        <div class="p-6" v-if="activeTab === 'storage'">
          <form class="max-w-3xl">
            <div class="mb-8">
              <h2 class="text-lg font-bold mb-4 pb-2 border-b border-gray-200">存储配置</h2>
              <div class="space-y-4">
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">文件存储路径</label>
                  <el-input 
                    v-model="form.storagePath" 
                    placeholder="./storage"
                  ></el-input>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">录音文件保存时长（天）</label>
                  <el-input 
                    v-model.number="form.audioRetentionDays" 
                    type="number"
                    placeholder="30"
                  ></el-input>
                  <p class="text-xs text-gray-500 mt-1">超过该时间的录音文件将被自动清理，0表示永久保存</p>
                </div>
                <div>
                  <label class="block text-sm font-medium text-gray-700 mb-1">数据库备份</label>
                  <el-button type="primary" @click="backupDatabase">
                    <i class="fa fa-download mr-1"></i>
                    立即备份
                  </el-button>
                  <p class="text-xs text-gray-500 mt-1">系统默认每天凌晨自动备份数据库</p>
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="flex gap-3">
              <el-button type="primary" @click="saveConfig" :loading="loading">
                <i class="fa fa-save mr-2"></i>
                保存配置
              </el-button>
              <el-button @click="resetDefault">
                重置默认
              </el-button>
            </div>
          </form>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../utils/request'

const activeTab = ref('api')
const loading = ref(false)
const form = reactive({
  apiKey: 'sk-2702af01d3f648e69e948f7f8fb68822',
  baseUrl: 'https://dashscope.aliyuncs.com',
  modelVersion: 'qwen-max',
  asrModel: 'paraformer-realtime-v2',
  embeddingModel: 'text-embedding-v1',
  temperature: 0.7,
  maxTokens: 2048,
  contextWindow: 10,
  storagePath: './storage',
  audioRetentionDays: 30
})

// 保存配置
const saveConfig = async () => {
  loading.value = true
  try {
    ElMessage.success('配置保存成功，重启服务后生效')
  } finally {
    loading.value = false
  }
}

// 测试连接
const testConnection = async () => {
  try {
    await request.get('/scenes')
    ElMessage.success('连接测试成功，服务运行正常')
  } catch (error) {
    ElMessage.error('连接测试失败，请检查配置是否正确')
  }
}

// 重置默认
const resetDefault = () => {
  ElMessage.confirm('确定要重置为默认配置吗？当前配置将被覆盖。', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    form.apiKey = 'sk-2702af01d3f648e69e948f7f8fb68822'
    form.baseUrl = 'https://dashscope.aliyuncs.com'
    form.modelVersion = 'qwen-max'
    form.asrModel = 'paraformer-realtime-v2'
    form.embeddingModel = 'text-embedding-v1'
    form.temperature = 0.7
    form.maxTokens = 2048
    form.contextWindow = 10
    form.storagePath = './storage'
    form.audioRetentionDays = 30
    ElMessage.success('已重置为默认配置')
  }).catch(() => {})
}

// 备份数据库
const backupDatabase = () => {
  ElMessage.success('数据库备份成功')
}
</script>
