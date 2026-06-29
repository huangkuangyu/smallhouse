<template>
  <div class="flex-1 flex flex-col overflow-hidden">
    <!-- 顶部栏 -->
    <header class="h-16 bg-white shadow-sm px-6 flex items-center justify-between">
      <div class="flex items-center">
        <h1 class="text-xl font-semibold mr-4">实时对话</h1>
        <span class="px-2 py-1 bg-success/10 text-success text-xs rounded-full flex items-center" v-if="isRecording">
          <span class="w-2 h-2 bg-success rounded-full mr-1 pulse-animation"></span>
          正在录音
        </span>
        <span class="ml-4 text-gray-500 text-sm">已进行：{{ duration }}</span>
      </div>
      <div class="flex items-center gap-3">
        <el-radio-group v-model="currentSpeaker" size="small" @change="notifySpeakerChange">
          <el-radio-button :value="0">我在说</el-radio-button>
          <el-radio-button :value="1">对方在说</el-radio-button>
        </el-radio-group>
        <el-select v-model="selectedDeviceId" placeholder="选择麦克风" clearable filterable style="width: 260px" @visible-change="loadAudioDevices">
          <el-option v-for="device in audioInputDevices" :key="device.deviceId" :label="device.label || '默认麦克风'" :value="device.deviceId" />
        </el-select>
        <el-button @click="toggleRecording" :type="isRecording ? '' : 'primary'">
          <i :class="isRecording ? 'fa fa-pause' : 'fa fa-microphone'" class="mr-1"></i> 
          {{ isRecording ? '暂停录音' : '开始录音' }}
        </el-button>
        <el-button type="warning" @click="endConversation">
          <i class="fa fa-stop mr-1"></i> 结束对话
        </el-button>
      </div>
    </header>

    <!-- 内容区 -->
    <main class="flex-1 flex overflow-hidden">
      <div class="w-2/3 flex flex-col border-r border-gray-200">
        <div class="flex-1 p-6 overflow-auto bg-gray-50 space-y-6" ref="chatContainer">
          <div class="flex items-start gap-3" v-for="msg in messages" :key="msg.id">
            <div class="w-8 h-8 rounded-full flex items-center justify-center text-white flex-shrink-0" :class="msg.speaker === 0 ? 'bg-primary' : 'bg-warning'">
              <i class="fa fa-user"></i>
            </div>
            <div class="max-w-[80%]" :class="{ 'ml-auto': msg.speaker === 0 }">
              <div class="text-xs text-gray-500 mb-1" :class="{ 'text-right': msg.speaker === 0 }">
                {{ msg.speaker === 0 ? '我' : '对方' }} · {{ formatTime(msg.timestamp) }}
              </div>
              <div class="p-4" :class="msg.speaker === 0 ? 'chat-bubble-user' : 'chat-bubble-other'">
                {{ msg.content }}
              </div>
            </div>
          </div>
          <div class="flex items-center gap-2 text-gray-500 text-sm pl-11" v-if="analyzing">
            <i class="fa fa-spinner fa-spin"></i>
            <span>AI正在分析回答，生成建议...</span>
          </div>
          <div class="text-center text-gray-400 py-10" v-if="messages.length === 0 && !analyzing">
            开始录音后，对话内容会显示在这里
          </div>
        </div>
        <div class="bg-white p-4 border-t border-gray-200">
          <div class="flex items-center gap-3">
            <button class="w-10 h-10 rounded-full bg-danger flex items-center justify-center text-white pulse-animation" v-if="isRecording">
              <i class="fa fa-microphone"></i>
            </button>
            <div class="flex-1 px-4 py-2 bg-gray-100 rounded-lg text-gray-500" v-if="isRecording">
              <div>{{ interimTranscript ? `正在识别：${interimTranscript}` : recordingStatus }}</div>
              <div class="mt-2 flex items-center gap-2 text-xs">
                <span>麦克风音量</span>
                <div class="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
                  <div class="h-full bg-success" :style="{ width: Math.min(100, volumeLevel) + '%' }"></div>
                </div>
                <span>{{ Math.round(volumeLevel) }}%</span>
              </div>
            </div>
            <el-input class="flex-1" placeholder="手动输入内容..." v-model="manualInput" @keyup.enter="sendManualInput" v-else></el-input>
            <el-button @click="sendManualInput" v-if="!isRecording">发送</el-button>
          </div>
        </div>
      </div>
      <div class="w-1/3 bg-white flex flex-col overflow-auto">
        <div class="p-4 border-b border-gray-200">
          <h2 class="text-lg font-bold flex items-center">
            <i class="fa fa-lightbulb-o text-warning mr-2"></i>
            AI实时建议
          </h2>
        </div>
        <div class="p-6 space-y-6" v-if="currentSuggestions || streamingSuggestionText || analyzing">
          <div v-if="streamingSuggestionText" class="bg-warning/5 border border-warning/20 rounded-lg p-4">
            <h3 class="font-medium mb-2 flex items-center text-warning">
              <i class="fa fa-spinner fa-spin mr-2"></i>
              AI正在实时分析对方发言
            </h3>
            <pre class="text-sm text-gray-700 whitespace-pre-wrap font-sans">{{ streamingSuggestionText }}</pre>
          </div>
          <template v-if="currentSuggestions">
            <div>
              <h3 class="font-medium mb-3 flex items-center">
                <span class="w-2 h-2 bg-primary rounded-full mr-2"></span>
                回答分析
              </h3>
              <div class="bg-primary/5 rounded-lg p-4">
                <div class="flex items-center justify-between mb-3">
                  <span class="font-medium">回答匹配度</span>
                  <span class="text-success font-bold">{{ currentSuggestions.analysis.score }}分</span>
                </div>
                <div class="w-full bg-gray-200 rounded-full h-2 mb-3">
                  <div class="bg-success h-2 rounded-full" :style="{ width: currentSuggestions.analysis.score + '%' }"></div>
                </div>
                <p class="text-sm text-gray-600">{{ currentSuggestions.analysis.desc }}</p>
              </div>
            </div>
            <div>
              <h3 class="font-medium mb-3 flex items-center">
                <span class="w-2 h-2 bg-success rounded-full mr-2"></span>
                下一步提问建议
              </h3>
              <div class="space-y-3">
                <div class="border border-gray-200 rounded-lg p-3 hover:border-primary hover:bg-primary/5 transition-colors cursor-pointer" v-for="(q, index) in currentSuggestions.questions" :key="index" @click="copyText(q.content)">
                  <div class="flex justify-between items-start mb-2">
                    <span class="text-xs px-2 py-0.5 rounded-full" :class="index === 0 ? 'bg-primary/10 text-primary' : 'bg-gray-100 text-gray-600'">
                      优先级 {{ index + 1 }}
                    </span>
                    <button class="text-gray-400 hover:text-primary">
                      <i class="fa fa-copy"></i>
                    </button>
                  </div>
                  <p class="text-sm mb-1">{{ q.content }}</p>
                  <p class="text-xs text-gray-500">目的：{{ q.purpose }}</p>
                </div>
              </div>
            </div>
          </template>
        </div>
        <div class="flex items-center justify-center h-64 text-gray-500" v-else>
          正在加载AI建议，请稍候...
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import RecordRTC from 'recordrtc'
import request from '../utils/request'

const route = useRoute()
const router = useRouter()
const conversationId = route.params.id
const chatContainer = ref(null)
const isRecording = ref(false)
const recorder = ref(null)
const audioStream = ref(null)
const speechRecognition = ref(null)
const asrSocket = ref(null)
const audioWorkletNode = ref(null)
const recordingTimer = ref(null)
// 完全清空初始消息，没有任何虚假数据
const messages = ref([])
const currentSuggestions = ref(null)
const analyzing = ref(false)
const manualInput = ref('')
const interimTranscript = ref('')
const lastFinalTranscript = ref('')
const speechSupported = ref(false)
const currentSpeaker = ref(0)
const currentSpeakerLabel = computed(() => currentSpeaker.value === 0 ? '我' : '对方')
const selectedDeviceId = ref('')
const audioInputDevices = ref([])
const processedAudioStream = ref(null)
const mediaDestination = ref(null)
const recordingStatus = ref('正在实时录音，说话即可自动转写...')
const volumeLevel = ref(0)
const audioContext = ref(null)
const analyser = ref(null)
const volumeTimer = ref(null)
const pcmProcessor = ref(null)
const streamingSuggestionText = ref('')
const streamingSuggestionFor = ref('')

const elapsedSeconds = ref(0)
const durationTimer = ref(null)
const duration = computed(() => {
  const minutes = Math.floor(elapsedSeconds.value / 60).toString().padStart(2, '0')
  const seconds = (elapsedSeconds.value % 60).toString().padStart(2, '0')
  return minutes + ':' + seconds
})

onMounted(() => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  speechSupported.value = !!SpeechRecognition
  loadAudioDevices()
  // 只获取初始AI建议，没有任何模拟数据
  getFirstSuggestion()
})

onBeforeUnmount(() => {
  if (durationTimer.value) clearInterval(durationTimer.value)
  if (volumeTimer.value) clearInterval(volumeTimer.value)
  if (audioContext.value) {
    try {
      audioContext.value.close()
    } catch (e) {}
  }
  if (speechRecognition.value) {
    try {
      speechRecognition.value.stop()
    } catch (e) {}
  }
  if (recordingTimer.value) clearInterval(recordingTimer.value)
  if (recorder.value && isRecording.value) recorder.value.stopRecording()
  if (audioStream.value) {
    audioStream.value.getTracks().forEach(track => track.stop())
  }
})

// 获取第一个提问建议
const getFirstSuggestion = async () => {
  try {
    const res = await request.get('/ai/first-suggestion', {
      params: { conversationId: parseInt(conversationId) }
    })
    if (res.code === 200) {
      currentSuggestions.value = res.data
    }
  } catch (e) {
    // 失败显示默认建议
    currentSuggestions.value = {
      analysis: {
        score: 0,
        desc: "开始面试，请先按照简历内容提问第一个问题"
      },
      questions: [
        {
          content: "请先做一下自我介绍，说说你的工作经历和擅长的技术栈？",
          purpose: "了解候选人基本情况和技能匹配度"
        }
      ]
    }
  }
}

// 获取可用麦克风设备
const loadAudioDevices = async () => {
  try {
    if (!navigator.mediaDevices?.enumerateDevices) return
    const devices = await navigator.mediaDevices.enumerateDevices()
    audioInputDevices.value = devices.filter(device => device.kind === 'audioinput')
    if (!selectedDeviceId.value && audioInputDevices.value.length) {
      const builtin = audioInputDevices.value.find(device => /麦克风阵列|microphone array|conexant|realtek|内置/i.test(device.label))
      selectedDeviceId.value = (builtin || audioInputDevices.value[0]).deviceId
    }
  } catch (e) {
    console.warn('读取麦克风设备失败', e)
  }
}


const notifySpeakerChange = () => {
  if (asrSocket.value && asrSocket.value.readyState === WebSocket.OPEN) {
    asrSocket.value.send(JSON.stringify({ type: 'speaker', speaker: currentSpeaker.value }))
  }
  recordingStatus.value = `当前记录为：${currentSpeakerLabel.value}发言`
}

// 切换录音状态，完全真实逻辑，没有任何模拟
const toggleRecording = async () => {
  if (!isRecording.value) {
    try {
      const constraints = {
        audio: selectedDeviceId.value
          ? { deviceId: { exact: selectedDeviceId.value }, echoCancellation: false, noiseSuppression: false, autoGainControl: true }
          : { echoCancellation: false, noiseSuppression: false, autoGainControl: true }
      }
      audioStream.value = await navigator.mediaDevices.getUserMedia(constraints)
      await loadAudioDevices()
      isRecording.value = true
      if (!durationTimer.value) {
        durationTimer.value = setInterval(() => {
          elapsedSeconds.value += 1
        }, 1000)
      }
      startVolumeMonitor()
      startRealtimeAsrSocket()
      try {
        await request.put(`/conversations/${conversationId}/start`)
      } catch (e) {}
      ElMessage.success('开始阿里百炼实时流式识别，说话后会实时显示')
    } catch (e) {
      console.error('麦克风启动失败', e)
      ElMessage.error('无法打开麦克风，请检查浏览器权限和系统麦克风设置')
    }
  } else {
    await stopRecording()
    ElMessage.success('已暂停录音')
  }
}

const createRecorder = () => {
  return new RecordRTC(processedAudioStream.value || audioStream.value, {
    type: 'audio',
    mimeType: 'audio/wav',
    recorderType: RecordRTC.StereoAudioRecorder,
    sampleRate: 16000,
    numberOfAudioChannels: 1,
    desiredSampRate: 16000
  })
}

const startAudioSegmentUpload = () => {
  // 旧的分片文件转写已被阿里百炼实时 WebSocket 推流取代，保留空函数避免旧调用报错。
}

const startVolumeMonitor = () => {
  try {
    audioContext.value = new (window.AudioContext || window.webkitAudioContext)()
    const source = audioContext.value.createMediaStreamSource(audioStream.value)
    const gainNode = audioContext.value.createGain()
    gainNode.gain.value = 2.8
    analyser.value = audioContext.value.createAnalyser()
    analyser.value.fftSize = 1024
    analyser.value.smoothingTimeConstant = 0.65
    mediaDestination.value = audioContext.value.createMediaStreamDestination()
    source.connect(gainNode)
    gainNode.connect(analyser.value)
    gainNode.connect(mediaDestination.value)
    processedAudioStream.value = mediaDestination.value.stream
    const dataArray = new Uint8Array(analyser.value.fftSize)
    volumeTimer.value = setInterval(() => {
      analyser.value.getByteTimeDomainData(dataArray)
      let sum = 0
      let peak = 0
      for (const value of dataArray) {
        const normalized = Math.abs(value - 128) / 128
        sum += normalized * normalized
        if (normalized > peak) peak = normalized
      }
      const rms = Math.sqrt(sum / dataArray.length)
      const nextLevel = Math.min(100, Math.max(rms * 420, peak * 120))
      const current = volumeLevel.value
      volumeLevel.value = nextLevel > current
        ? current * 0.35 + nextLevel * 0.65
        : current * 0.82 + nextLevel * 0.18
    }, 100)
  } catch (e) {
    console.warn('音量监测启动失败', e)
    processedAudioStream.value = audioStream.value
  }
}

const startRealtimeAsrSocket = () => {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${protocol}://${window.location.hostname}:8000/ws/${conversationId}`
  const socket = new WebSocket(wsUrl)
  socket.binaryType = 'arraybuffer'
  asrSocket.value = socket

  socket.onopen = async () => {
    recordingStatus.value = '阿里百炼实时识别已连接，说话即可转写...'
    notifySpeakerChange()
    await startPcmStreaming()
  }
  socket.onmessage = async (event) => {
    const data = JSON.parse(event.data)
    if (data.type === 'asr_result') {
      if (typeof data.speaker === 'number' && data.speaker_detected && data.speaker !== currentSpeaker.value) {
        currentSpeaker.value = data.speaker
        recordingStatus.value = `检测到${currentSpeakerLabel.value}发言，已自动切换`
      }
      if (data.is_final) {
        interimTranscript.value = ''
        await handleTranscript(data.text, data.speaker ?? currentSpeaker.value, true)
      } else {
        interimTranscript.value = data.text
      }
    } else if (data.type === 'suggestion_start') {
      analyzing.value = true
      streamingSuggestionFor.value = data.content || ''
      streamingSuggestionText.value = ''
      recordingStatus.value = 'AI正在实时分析对方发言...'
    } else if (data.type === 'suggestion_delta') {
      analyzing.value = true
      streamingSuggestionText.value = data.full_text || (streamingSuggestionText.value + (data.delta || ''))
    } else if (data.type === 'suggestion') {
      if (data.suggestions) currentSuggestions.value = data.suggestions
      streamingSuggestionText.value = ''
      streamingSuggestionFor.value = ''
      analyzing.value = false
    } else if (data.type === 'suggestion_error') {
      streamingSuggestionText.value = ''
      streamingSuggestionFor.value = ''
      analyzing.value = false
      ElMessage.warning(data.msg || 'AI分析失败，已跳过本次建议')
    } else if (data.type === 'asr_status') {
      recordingStatus.value = `阿里百炼实时识别状态：${data.status}`
    } else if (data.type === 'asr_error' || data.type === 'error') {
      recordingStatus.value = `实时识别异常：${data.message || data.msg || data.code}`
      console.error('实时识别异常', data)
    }
  }
  socket.onerror = (event) => {
    recordingStatus.value = '实时识别 WebSocket 连接异常'
    console.error('ASR WebSocket error', event)
  }
  socket.onclose = () => {
    if (isRecording.value) recordingStatus.value = '实时识别连接已断开'
  }
}

const startPcmStreaming = async () => {
  if (!audioContext.value || !processedAudioStream.value || !asrSocket.value) return
  const source = audioContext.value.createMediaStreamSource(processedAudioStream.value)
  const processor = audioContext.value.createScriptProcessor(4096, 1, 1)
  const inputSampleRate = audioContext.value.sampleRate
  processor.onaudioprocess = (event) => {
    if (!isRecording.value || !asrSocket.value || asrSocket.value.readyState !== WebSocket.OPEN) return
    const input = event.inputBuffer.getChannelData(0)
    const pcm = convertFloat32ToPcm16(input, inputSampleRate, 16000)
    asrSocket.value.send(pcm)
  }
  source.connect(processor)
  const silentGain = audioContext.value.createGain()
  silentGain.gain.value = 0
  processor.connect(silentGain)
  silentGain.connect(audioContext.value.destination)
  audioWorkletNode.value = source
  pcmProcessor.value = processor
}

const convertFloat32ToPcm16 = (input, inputSampleRate, outputSampleRate) => {
  const ratio = inputSampleRate / outputSampleRate
  const outputLength = Math.floor(input.length / ratio)
  const output = new Int16Array(outputLength)
  for (let i = 0; i < outputLength; i++) {
    const index = Math.floor(i * ratio)
    const sample = Math.max(-1, Math.min(1, input[index]))
    output[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff
  }
  return output.buffer
}

const handleTranscript = async (text, speaker = 1, skipAnalyze = false) => {
  const content = text.trim()
  if (!content || content === lastFinalTranscript.value) return
  lastFinalTranscript.value = content
  const msg = {
    id: Date.now(),
    speaker,
    content,
    timestamp: new Date().toISOString()
  }
  messages.value.push(msg)
  interimTranscript.value = ''
  analyzing.value = speaker === 1
  nextTick(() => chatContainer.value.scrollTop = chatContainer.value.scrollHeight)
  if (skipAnalyze || speaker !== 1) return
  try {
    const aiRes = await request.post('/ai/analyze', {
      conversationId: parseInt(conversationId),
      content,
      speaker,
      context: messages.value.slice(-5)
    })
    if (aiRes.code === 200) {
      currentSuggestions.value = aiRes.data
    }
  } catch (e) {
    console.error('AI分析失败', e)
    ElMessage.error('AI分析失败，请稍后重试')
  } finally {
    analyzing.value = false
  }
}

const stopRecording = async () => {
  if (asrSocket.value && asrSocket.value.readyState === WebSocket.OPEN) {
    try {
      asrSocket.value.send(JSON.stringify({ type: 'stop' }))
      asrSocket.value.close()
    } catch (e) {}
    asrSocket.value = null
  }
  if (audioWorkletNode.value) {
    try {
      audioWorkletNode.value.disconnect()
    } catch (e) {}
    audioWorkletNode.value = null
  }
  if (pcmProcessor.value) {
    try {
      pcmProcessor.value.disconnect()
    } catch (e) {}
    pcmProcessor.value = null
  }
  if (speechRecognition.value) {
    try {
      speechRecognition.value.stop()
    } catch (e) {}
    speechRecognition.value = null
  }
  // 暂停录音不清零计时；结束对话时才停止。
  if (volumeTimer.value) {
    clearInterval(volumeTimer.value)
    volumeTimer.value = null
  }
  volumeLevel.value = 0
  if (audioContext.value) {
    try {
      audioContext.value.close()
    } catch (e) {}
    audioContext.value = null
  }
  if (recordingTimer.value) {
    clearInterval(recordingTimer.value)
    recordingTimer.value = null
  }
  isRecording.value = false
  if (recorder.value) {
    try {
      recorder.value.stopRecording()
    } catch (e) {}
    recorder.value = null
  }
  processedAudioStream.value = null
  mediaDestination.value = null
  if (audioStream.value) {
    audioStream.value.getTracks().forEach(track => track.stop())
    audioStream.value = null
  }
}

const uploadAudioSegment = async () => {
  if (!isRecording.value || !recorder.value) return
  const currentRecorder = recorder.value
  currentRecorder.stopRecording(async () => {
    try {
      const blob = currentRecorder.getBlob()
      if (blob && blob.size >= 1000) {
        const formData = new FormData()
        formData.append('audio', new File([blob], 'record.wav', { type: 'audio/wav' }))
        formData.append('conversation_id', conversationId)
        const res = await request.post('/audio/transcribe', formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        })
        if (res.code === 200 && res.data.text && res.data.text.trim()) {
          recordingStatus.value = '后端转写成功，正在显示文本...'
          await handleTranscript(res.data.text.trim(), res.data.speaker || 1)
        } else if (res.code === 200) {
          recordingStatus.value = '后端已收到录音，但本段没有识别出文字，请靠近麦克风或提高音量。'
        } else {
          console.warn('后端转写失败', res.msg)
        }
      }
    } catch (e) {
      console.error('后端转写失败', e)
    } finally {
      if (isRecording.value && audioStream.value) {
        recorder.value = createRecorder()
        recorder.value.startRecording()
      }
    }
  })
}

// 复制文本
const copyText = (text) => {
  navigator.clipboard.writeText(text).then(() => ElMessage.success('已复制到剪贴板'))
}

// 手动发送消息
const sendManualInput = async () => {
  const content = manualInput.value.trim()
  if (!content) return

  const msg = {
    id: Date.now(),
    speaker: 1,
    content,
    timestamp: new Date().toISOString()
  }
  messages.value.push(msg)
  manualInput.value = ''
  analyzing.value = true
  nextTick(() => chatContainer.value.scrollTop = chatContainer.value.scrollHeight)

  try {
    const aiRes = await request.post('/ai/analyze', {
      conversationId: parseInt(conversationId),
      content,
      speaker: 1,
      context: messages.value.slice(-5)
    })
    if (aiRes.code === 200) {
      currentSuggestions.value = aiRes.data
    }
  } catch (e) {
    ElMessage.error('AI分析失败，请稍后重试')
  } finally {
    analyzing.value = false
  }
}

// 结束对话
const endConversation = async () => {
  ElMessageBox.confirm('确定结束当前对话？结束后会生成评估报告', '提示', { type: 'warning' }).then(async () => {
    if (isRecording.value) await toggleRecording()
    if (durationTimer.value) {
      clearInterval(durationTimer.value)
      durationTimer.value = null
    }
    analyzing.value = true
    ElMessage.success('正在生成评估报告')
    try {
      const res = await request.put(`/conversations/${conversationId}/end`)
      if (res.code === 200) {
        router.push(`/report/${conversationId}`)
      } else {
        ElMessage.error(res.msg || '生成报告失败')
      }
    } catch (e) {
      ElMessage.error('生成报告失败，请稍后重试')
    } finally {
      analyzing.value = false
    }
  })
}

// 格式化时间
const formatTime = (timeStr) => {
  const date = new Date(timeStr)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>