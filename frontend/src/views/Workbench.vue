<template>
  <div class="flex-1 flex flex-col overflow-hidden">
    <!-- 顶部栏 -->
    <header class="h-16 bg-white shadow-sm px-6 flex items-center justify-between">
      <h1 class="text-xl font-semibold">工作台</h1>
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
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- 左侧：场景选择 -->
        <div class="lg:col-span-2 space-y-6">
          <div class="bg-white rounded-xl p-6 card-shadow">
            <h2 class="text-lg font-bold mb-4 flex items-center">
              <i class="fa fa-th-large text-primary mr-2"></i>
              选择对话场景
            </h2>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
              <!-- 技术面试场景 -->
              <label class="cursor-pointer" v-for="scene in scenes" :key="scene.id">
                <input type="radio" name="scene" class="hidden" v-model="selectedSceneId" :value="scene.id">
                <div 
                  class="border-2 rounded-lg p-4 h-full transition-colors"
                  :class="{ 
                    'border-primary bg-primary/5': selectedSceneId === scene.id,
                    'border-gray-200 hover:border-primary hover:bg-primary/5': selectedSceneId !== scene.id 
                  }"
                >
                  <div class="flex justify-between items-start mb-3">
                    <div 
                      class="w-10 h-10 rounded-lg flex items-center justify-center"
                      :class="[
                        scene.id === 1 ? 'bg-primary/20' : scene.id === 2 ? 'bg-warning/20' : 'bg-success/20',
                        scene.id === 1 ? 'text-primary' : scene.id === 2 ? 'text-warning' : 'text-success'
                      ]"
                    >
                      <i :class="scene.icon"></i>
                    </div>
                    <div 
                      v-if="selectedSceneId === scene.id"
                      class="w-5 h-5 rounded-full bg-primary flex items-center justify-center text-white text-xs"
                    >
                      <i class="fa fa-check"></i>
                    </div>
                    <div 
                      v-else
                      class="w-5 h-5 rounded-full border-2 border-gray-300"
                    ></div>
                  </div>
                  <h3 class="font-bold mb-1">{{ scene.name }}</h3>
                  <p class="text-sm text-gray-500">{{ scene.description }}</p>
                </div>
              </label>
            </div>
          </div>

          <!-- 资料上传 -->
          <div class="bg-white rounded-xl p-6 card-shadow">
            <h2 class="text-lg font-bold mb-4 flex items-center">
              <i class="fa fa-upload text-primary mr-2"></i>
              上传参考资料
            </h2>
            <el-upload
              class="upload-demo"
              action="/api/materials/upload"
              :data="{ scene_id: selectedSceneId }"
              :on-success="handleUploadSuccess"
              :before-upload="beforeUpload"
              multiple
              accept=".pdf,.docx,.md,.txt"
            >
              <div class="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-primary transition-colors cursor-pointer">
                <i class="fa fa-cloud-upload text-4xl text-gray-400 mb-3"></i>
                <p class="text-gray-600 mb-1">拖拽文件到此处，或点击上传</p>
                <p class="text-sm text-gray-500">支持PDF、Word、Markdown、TXT格式，最大50MB</p>
                <el-button type="primary" class="mt-4">选择文件</el-button>
              </div>
            </el-upload>

            <!-- 已上传文件列表 -->
            <div class="space-y-3 mt-4" v-if="uploadedMaterials.length > 0">
              <div 
                class="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                v-for="file in uploadedMaterials" 
                :key="file.id"
              >
                <div class="flex items-center">
                  <i 
                    class="fa text-xl mr-3"
                    :class="{
                      'fa-file-pdf-o text-danger': file.file_type === 'pdf',
                      'fa-file-word-o text-primary': file.file_type === 'docx',
                      'fa-file-text-o text-warning': file.file_type === 'md' || file.file_type === 'txt'
                    }"
                  ></i>
                  <div>
                    <p class="font-medium">{{ file.name }}</p>
                    <p class="text-xs text-gray-500">解析完成</p>
                  </div>
                </div>
                <button class="text-gray-400 hover:text-danger" @click="deleteMaterial(file)">
                  <i class="fa fa-trash-o"></i>
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 右侧：创建对话 -->
        <div>
          <div class="bg-white rounded-xl p-6 card-shadow sticky top-6">
            <h2 class="text-lg font-bold mb-4 flex items-center">
              <i class="fa fa-plus-circle text-primary mr-2"></i>
              创建新对话
            </h2>
            <form class="space-y-4">
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">对话标题</label>
                <el-input 
                  v-model="form.title" 
                  placeholder="比如：张三-技术面试"
                ></el-input>
              </div>
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">提问偏好</label>
                <el-select v-model="form.preference" placeholder="请选择">
                  <el-option label="深挖型（深入考察技术深度）" value="deep"></el-option>
                  <el-option label="友好型（轻松交流，降低压力）" value="friendly"></el-option>
                  <el-option label="压力型（高强度提问，考察抗压能力）" value="stress"></el-option>
                </el-select>
              </div>
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">评价权重</label>
                <div class="space-y-2">
                  <div>
                    <div class="flex justify-between text-sm mb-1">
                      <span>技术能力</span>
                      <span>{{ form.weights.technical }}%</span>
                    </div>
                    <el-slider v-model="form.weights.technical" :min="0" :max="100"></el-slider>
                  </div>
                  <div>
                    <div class="flex justify-between text-sm mb-1">
                      <span>沟通能力</span>
                      <span>{{ form.weights.communication }}%</span>
                    </div>
                    <el-slider v-model="form.weights.communication" :min="0" :max="100"></el-slider>
                  </div>
                  <div>
                    <div class="flex justify-between text-sm mb-1">
                      <span>逻辑思维</span>
                      <span>{{ form.weights.logic }}%</span>
                    </div>
                    <el-slider v-model="form.weights.logic" :min="0" :max="100"></el-slider>
                  </div>
                </div>
              </div>
              <el-button 
                type="primary" 
                class="w-full"
                :disabled="!selectedSceneId || !form.title"
                @click="createConversation"
                :loading="loading"
              >
                <i class="fa fa-play-circle mr-2"></i>
                开始对话
              </el-button>
            </form>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../utils/request'

const router = useRouter()
const scenes = ref([])
const selectedSceneId = ref(null)
const uploadedMaterials = ref([])
const loading = ref(false)
const form = ref({
  title: '',
  preference: 'deep',
  weights: {
    technical: 60,
    communication: 20,
    logic: 20
  }
})

onMounted(() => {
  getScenes()
})

// 获取场景列表
const getScenes = async () => {
  const res = await request.get('/scenes')
  if (res.code === 200) {
    scenes.value = res.data.map(item => ({
      ...item,
      icon: item.id === 1 ? 'fa-code' : item.id === 2 ? 'fa-users' : 'fa-handshake-o'
    }))
    if (scenes.value.length > 0) {
      selectedSceneId.value = scenes.value[0].id
    }
  }
}

// 上传前校验
const beforeUpload = (file) => {
  const allowedTypes = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'text/markdown', 'text/plain']
  const isAllowed = allowedTypes.includes(file.type) || file.name.endsWith('.md') || file.name.endsWith('.txt')
  if (!isAllowed) {
    ElMessage.error('不支持的文件格式')
    return false
  }
  const isLt50M = file.size / 1024 / 1024 < 50
  if (!isLt50M) {
    ElMessage.error('文件大小不能超过50MB')
    return false
  }
  return true
}

// 上传成功回调
const handleUploadSuccess = (res) => {
  if (res.code === 200) {
    uploadedMaterials.value.push(res.data)
    ElMessage.success('上传成功')
  } else {
    ElMessage.error(res.msg || '上传失败')
  }
}

// 删除上传的文件
const deleteMaterial = (file) => {
  const index = uploadedMaterials.value.findIndex(item => item.id === file.id)
  if (index > -1) {
    uploadedMaterials.value.splice(index, 1)
  }
}

// 创建对话
const createConversation = async () => {
  loading.value = true
  try {
    const materialIds = uploadedMaterials.value.map(item => item.id)
    const res = await request.post('/conversations/create', null, {
      params: {
        title: form.value.title,
        scene_id: selectedSceneId.value,
        material_ids: JSON.stringify(materialIds),
        config: JSON.stringify({
          preference: form.value.preference,
          weights: form.value.weights
        })
      }
    })
    if (res.code === 200) {
      ElMessage.success('创建成功')
      router.push(`/conversation/${res.data.id}`)
    } else {
      ElMessage.error(res.msg || '创建失败')
    }
  } finally {
    loading.value = false
  }
}
</script>
