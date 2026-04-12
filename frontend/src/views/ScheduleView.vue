<script setup>
import { ref, onMounted, computed } from 'vue'
import api from '@/api/request'

const currentWeek = ref(1)
const schedule = ref([])
const loading = ref(true)

const dayNames = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']

async function fetchSchedule() {
  loading.value = true
  try {
    const res = await api.get('/api/courses/schedule/week', { params: { week: currentWeek.value } })
    schedule.value = res.data.data.items
  } catch {
    schedule.value = []
  } finally {
    loading.value = false
  }
}

function prevWeek() {
  if (currentWeek.value > 1) {
    currentWeek.value--
    fetchSchedule()
  }
}

function nextWeek() {
  currentWeek.value++
  fetchSchedule()
}

/** 按星期分组 */
const groupedByDay = computed(() => {
  const groups = {}
  for (const item of schedule.value) {
    const day = item.day_of_week
    if (!groups[day]) groups[day] = []
    groups[day].push(item)
  }
  return groups
})

onMounted(fetchSchedule)
</script>

<template>
  <div>
    <h2 class="text-xl font-bold text-gray-800 mb-6">查看课表</h2>

    <!-- 周次导航 -->
    <div class="flex items-center gap-4 mb-6">
      <button @click="prevWeek" :disabled="currentWeek <= 1"
        class="px-3 py-1.5 bg-white border border-gray-300 rounded-lg text-sm hover:bg-gray-50 disabled:opacity-50 cursor-pointer">
        上一周
      </button>
      <div class="flex items-center gap-2">
        <span class="text-sm text-gray-600">第</span>
        <input v-model.number="currentWeek" @change="fetchSchedule" type="number" min="1" max="30"
          class="w-16 px-2 py-1.5 border border-gray-300 rounded-lg text-sm text-center outline-none focus:ring-2 focus:ring-blue-500" />
        <span class="text-sm text-gray-600">周</span>
      </div>
      <button @click="nextWeek"
        class="px-3 py-1.5 bg-white border border-gray-300 rounded-lg text-sm hover:bg-gray-50 cursor-pointer">
        下一周
      </button>
    </div>

    <div v-if="loading" class="text-center py-10 text-gray-400">加载中...</div>

    <div v-else-if="schedule.length === 0" class="text-center py-10 text-gray-400">本周没有课程</div>

    <!-- 课表日历 -->
    <div v-else class="grid grid-cols-7 gap-3">
      <div v-for="day in 7" :key="day" class="min-h-32">
        <div class="text-xs font-medium text-gray-500 mb-2 text-center">{{ dayNames[day] }}</div>
        <div v-for="item in (groupedByDay[day] || [])" :key="item.course_id"
          class="p-2.5 rounded-lg text-xs mb-2 border"
          :class="item.has_class_this_week ? 'bg-blue-50 border-blue-200 text-blue-700' : 'bg-gray-50 border-gray-200 text-gray-400'">
          <div class="font-medium">{{ item.name }}</div>
          <div class="mt-1">{{ item.course_code }}</div>
          <div class="mt-1">第 {{ item.start_period }}-{{ item.end_period }} 节</div>
          <div v-if="!item.has_class_this_week" class="mt-1 italic">本周不上</div>
        </div>
      </div>
    </div>
  </div>
</template>
