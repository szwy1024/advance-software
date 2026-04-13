<script setup>
import { ref, onMounted } from 'vue'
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

onMounted(async () => {
  try {
    const res = await api.get('/api/courses/schedule/current')
    if (res.data.data) {
      currentCourse.value = res.data.data
      connect(currentCourse.value.course_id)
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
