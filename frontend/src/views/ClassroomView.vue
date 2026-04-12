<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api/request'
import { role } from '@/stores/auth'

const currentCourse = ref(null)
const noCourse = ref(false)
const loading = ref(true)

onMounted(async () => {
  try {
    const res = await api.get('/api/courses/schedule/current')
    if (res.data.data) {
      currentCourse.value = res.data.data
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

    <div v-else class="space-y-6">
      <!-- 课程信息卡片 -->
      <div class="bg-white rounded-xl border border-gray-200 p-6">
        <div class="flex items-center justify-between mb-4">
          <div>
            <h3 class="text-lg font-semibold text-gray-800">{{ currentCourse.name }}</h3>
            <p class="text-sm text-gray-500">{{ currentCourse.course_code }} · {{ currentCourse.teacher_name }}</p>
          </div>
          <div class="flex gap-4 text-sm">
            <div class="text-center">
              <div class="text-2xl font-bold text-blue-600">{{ currentCourse.online_count }}</div>
              <div class="text-gray-400">在线</div>
            </div>
            <div class="text-center">
              <div class="text-2xl font-bold text-gray-600">{{ currentCourse.total_enrolled }}</div>
              <div class="text-gray-400">总人数</div>
            </div>
          </div>
        </div>
        <div class="text-xs text-gray-400">
          当前时段: Epoch {{ currentCourse.current_epoch }} · 刷新周期: {{ currentCourse.epoch_interval }} 分钟
        </div>
      </div>

      <!-- 占位：WebSocket 实时交互区域（5.2 阶段实现） -->
      <div class="bg-white rounded-xl border border-gray-200 p-6 text-center text-gray-400">
        <p v-if="role === 'teacher'">教师学情统计面板 — 将在下一阶段实现（ECharts 柱状图 + 饼图 + Timeline）</p>
        <p v-else>学生表情打分面板 + 讨论区 — 将在下一阶段实现</p>
      </div>
    </div>
  </div>
</template>
