<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import api from '@/api/request'
import { role } from '@/stores/auth'
import { useClassroomWS } from '@/composables/useClassroomWS'
import TeacherBoard from '@/components/TeacherBoard.vue'
import StudentBoard from '@/components/StudentBoard.vue'

const currentCourse = ref(null)
const noCourse = ref(false)
const loading = ref(true)

// 顶层调用 composable（确保 onBeforeUnmount 注册 & refs 可追踪）
const {
  connected,
  onlineCount,
  totalEnrolled,
  realtimeStats,
  chatMessages,
  historyEpochs,
  connect,
  sendEmoji,
  sendChat,
} = useClassroomWS()

// ---- 倒计时 ----
const countdown = ref('')
const currentEpoch = ref(0)
let countdownTimer = null
let epochIntervalMin = 5 // 缓存刷新周期

function startCountdown(epochEndTs) {
  if (countdownTimer) clearInterval(countdownTimer)

  function tick() {
    const remaining = Math.max(0, Math.floor(epochEndTs - Date.now() / 1000))
    const min = Math.floor(remaining / 60)
    const sec = remaining % 60
    countdown.value = `${min}:${String(sec).padStart(2, '0')}`
  }
  tick()
  countdownTimer = setInterval(tick, 1000)
}

// 当 epoch_completed 到达时，自动开始下一个 epoch 的倒计时
watch(
  () => historyEpochs.value.length,
  (newLen, oldLen) => {
    if (newLen > oldLen && currentCourse.value) {
      // 最新结算的 epoch
      const lastSettled = historyEpochs.value[newLen - 1]
      const nextEpoch = (lastSettled?.epoch_number ?? currentEpoch.value) + 1
      currentEpoch.value = nextEpoch

      // 下一个 epoch 结束时间 = 上一个结束时间 + interval
      const nextEndTs = Date.now() / 1000 + epochIntervalMin * 60
      startCountdown(nextEndTs)
    }
  }
)

onBeforeUnmount(() => {
  if (countdownTimer) clearInterval(countdownTimer)
})

onMounted(async () => {
  try {
    const res = await api.get('/api/courses/schedule/current')
    if (res.data.data) {
      currentCourse.value = res.data.data
      const courseId = currentCourse.value.course_id
      currentEpoch.value = currentCourse.value.current_epoch ?? 0
      epochIntervalMin = currentCourse.value.epoch_interval ?? 5

      // 用 REST 响应初始化在线人数
      onlineCount.value = currentCourse.value.online_count ?? 0
      totalEnrolled.value = currentCourse.value.total_enrolled ?? 0

      // 启动倒计时
      if (currentCourse.value.epoch_end_ts) {
        startCountdown(currentCourse.value.epoch_end_ts)
      }

      // 并行加载聊天记录和历史统计，同时连接 WS
      connect(courseId)

      const [chatRes, statsRes, realtimeRes] = await Promise.allSettled([
        api.get(`/api/courses/${courseId}/chat`),
        api.get(`/api/courses/${courseId}/statistics/today`),
        api.get(`/api/courses/${courseId}/realtime`),
      ])

      if (chatRes.status === 'fulfilled' && chatRes.value.data.data) {
        chatMessages.value = chatRes.value.data.data
      }
      if (statsRes.status === 'fulfilled' && statsRes.value.data.data) {
        historyEpochs.value = statsRes.value.data.data
      }
      if (realtimeRes.status === 'fulfilled' && realtimeRes.value.data.data) {
        realtimeStats.value = realtimeRes.value.data.data
      }
    } else {
      noCourse.value = true
    }
  } catch {
    noCourse.value = true
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <h2 class="text-xl font-bold text-gray-800 mb-6">课堂</h2>

    <div v-if="loading" class="text-center py-20 text-gray-400">加载中...</div>

    <div v-else-if="noCourse" class="text-center py-20">
      <div class="text-6xl mb-4">📭</div>
      <p class="text-lg text-gray-500">当前没有课程</p>
    </div>

    <div v-else class="space-y-4">
      <!-- 课程信息卡片 -->
      <div class="bg-white rounded-xl border border-gray-200 p-5">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="text-lg font-semibold text-gray-800">{{ currentCourse.name }}</h3>
            <p class="text-sm text-gray-500 mt-1">{{ currentCourse.course_code }} · {{ currentCourse.teacher_name }}</p>
          </div>
          <div class="flex items-center gap-4">
            <!-- 连接状态指示灯 -->
            <div class="flex items-center gap-1.5">
              <span class="inline-block w-2.5 h-2.5 rounded-full" :class="connected ? 'bg-green-500' : 'bg-red-500'"></span>
              <span class="text-xs text-gray-500">{{ connected ? '已连接' : '未连接' }}</span>
            </div>
            <!-- Epoch 倒计时 -->
            <div class="flex items-center gap-1.5 bg-gray-100 px-3 py-1.5 rounded-lg">
              <span class="text-xs text-gray-500">Epoch {{ currentEpoch }}</span>
              <span class="text-sm font-mono font-bold text-blue-600">{{ countdown }}</span>
            </div>
            <div class="text-xs text-gray-400">
              刷新周期: {{ currentCourse.epoch_interval }} 分钟
            </div>
          </div>
        </div>
      </div>

      <!-- ====== 师生视图严格物理隔离 ====== -->
      <TeacherBoard
        v-if="role === 'teacher'"
        :realtime-stats="realtimeStats"
        :chat-messages="chatMessages"
        :history-epochs="historyEpochs"
        :online-count="onlineCount"
        :total-enrolled="totalEnrolled"
        :send-chat="sendChat"
      />

      <StudentBoard
        v-else-if="role === 'student'"
        :online-count="onlineCount"
        :total-enrolled="totalEnrolled"
        :chat-messages="chatMessages"
        :send-emoji="sendEmoji"
        :send-chat="sendChat"
      />
    </div>
  </div>
</template>
