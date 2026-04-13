<script setup>
import { ref, onMounted, computed } from 'vue'
import api from '@/api/request'

const currentWeek = ref(1)
const schedule = ref([])
const loading = ref(true)

const dayNames = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const periods = [
  { no: 1,  start: '07:50', end: '08:35' },
  { no: 2,  start: '08:40', end: '09:25' },
  { no: 3,  start: '09:45', end: '10:30' },
  { no: 4,  start: '10:35', end: '11:20' },
  { no: 5,  start: '11:25', end: '12:10' },
  { no: 6,  start: '12:15', end: '13:00' },
  { no: 7,  start: '13:05', end: '13:50' },
  { no: 8,  start: '14:00', end: '14:45' },
  { no: 9,  start: '14:50', end: '15:35' },
  { no: 10, start: '15:55', end: '16:40' },
  { no: 11, start: '16:45', end: '17:30' },
  { no: 12, start: '17:35', end: '18:20' },
  { no: 13, start: '19:30', end: '20:15' },
  { no: 14, start: '20:20', end: '21:05' },
  { no: 15, start: '21:10', end: '21:55' },
]

// 课程颜色循环
const courseColors = [
  { bg: 'bg-blue-100',   border: 'border-blue-300',   text: 'text-blue-800',   dimBg: 'bg-blue-50',   dimBorder: 'border-blue-200',   dimText: 'text-blue-400' },
  { bg: 'bg-green-100',  border: 'border-green-300',  text: 'text-green-800',  dimBg: 'bg-green-50',  dimBorder: 'border-green-200',  dimText: 'text-green-400' },
  { bg: 'bg-purple-100', border: 'border-purple-300', text: 'text-purple-800', dimBg: 'bg-purple-50', dimBorder: 'border-purple-200', dimText: 'text-purple-400' },
  { bg: 'bg-orange-100', border: 'border-orange-300', text: 'text-orange-800', dimBg: 'bg-orange-50', dimBorder: 'border-orange-200', dimText: 'text-orange-400' },
  { bg: 'bg-pink-100',   border: 'border-pink-300',   text: 'text-pink-800',   dimBg: 'bg-pink-50',   dimBorder: 'border-pink-200',   dimText: 'text-pink-400' },
  { bg: 'bg-teal-100',   border: 'border-teal-300',   text: 'text-teal-800',   dimBg: 'bg-teal-50',   dimBorder: 'border-teal-200',   dimText: 'text-teal-400' },
  { bg: 'bg-indigo-100', border: 'border-indigo-300', text: 'text-indigo-800', dimBg: 'bg-indigo-50', dimBorder: 'border-indigo-200', dimText: 'text-indigo-400' },
  { bg: 'bg-red-100',    border: 'border-red-300',    text: 'text-red-800',    dimBg: 'bg-red-50',    dimBorder: 'border-red-200',    dimText: 'text-red-400' },
]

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

/**
 * 为每个课程分配颜色索引（按 course_id 稳定映射）。
 * 返回 Map<course_id, colorIndex>
 */
const colorMap = computed(() => {
  const map = new Map()
  const ids = [...new Set(schedule.value.map(c => c.course_id))]
  ids.forEach((id, i) => map.set(id, i % courseColors.length))
  return map
})

/**
 * 构建网格数据: gridCells[day][period] = course | null
 * 对于跨节课程，只在 start_period 存储，其余行标记为 'spanned'
 */
const gridCells = computed(() => {
  const grid = {}
  for (let day = 1; day <= 7; day++) {
    grid[day] = {}
  }
  for (const item of schedule.value) {
    const day = item.day_of_week
    // 在 start_period 放置课程，其余标记占位
    grid[day][item.start_period] = item
    for (let p = item.start_period + 1; p <= item.end_period; p++) {
      grid[day][p] = 'spanned'
    }
  }
  return grid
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

    <!-- 课表网格 -->
    <div v-else class="bg-white rounded-xl border border-gray-200 overflow-auto">
      <table class="w-full border-collapse min-w-[800px]">
        <!-- 表头：星期 -->
        <thead>
          <tr>
            <th class="sticky left-0 z-10 bg-gray-50 border-b border-r border-gray-200 px-2 py-3 text-xs font-medium text-gray-500 w-24">
              节次
            </th>
            <th v-for="(name, idx) in dayNames" :key="idx"
              class="bg-gray-50 border-b border-r border-gray-200 px-2 py-3 text-xs font-medium text-gray-500 text-center last:border-r-0">
              {{ name }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="period in periods" :key="period.no">
            <!-- 左侧：节次 + 时间 -->
            <td class="sticky left-0 z-10 bg-white border-b border-r border-gray-200 px-2 py-1 text-center align-top">
              <div class="text-xs font-medium text-gray-700">第{{ period.no }}节</div>
              <div class="text-[10px] text-gray-400 leading-tight">{{ period.start }}</div>
              <div class="text-[10px] text-gray-400 leading-tight">{{ period.end }}</div>
            </td>
            <!-- 每天的单元格 -->
            <td v-for="day in 7" :key="day"
              class="border-b border-r border-gray-100 p-0 relative last:border-r-0 h-14"
              :class="{ 'hidden-cell': gridCells[day]?.[period.no] === 'spanned' }"
              v-show="gridCells[day]?.[period.no] !== 'spanned'"
              :rowspan="gridCells[day]?.[period.no] && gridCells[day]?.[period.no] !== 'spanned'
                ? (gridCells[day][period.no].end_period - gridCells[day][period.no].start_period + 1)
                : 1">
              <!-- 课程卡片 -->
              <div v-if="gridCells[day]?.[period.no] && gridCells[day]?.[period.no] !== 'spanned'"
                class="absolute inset-0.5 rounded-lg border p-1.5 flex flex-col justify-center items-center text-center overflow-hidden"
                :class="gridCells[day][period.no].has_class_this_week
                  ? [courseColors[colorMap.get(gridCells[day][period.no].course_id)].bg,
                     courseColors[colorMap.get(gridCells[day][period.no].course_id)].border,
                     courseColors[colorMap.get(gridCells[day][period.no].course_id)].text]
                  : [courseColors[colorMap.get(gridCells[day][period.no].course_id)].dimBg,
                     courseColors[colorMap.get(gridCells[day][period.no].course_id)].dimBorder,
                     courseColors[colorMap.get(gridCells[day][period.no].course_id)].dimText,
                     'border-dashed']">
                <div class="text-xs font-semibold leading-tight truncate w-full">
                  {{ gridCells[day][period.no].name }}
                </div>
                <div class="text-[10px] opacity-70 leading-tight truncate w-full mt-0.5">
                  {{ gridCells[day][period.no].course_code }}
                </div>
                <div v-if="!gridCells[day][period.no].has_class_this_week"
                  class="text-[10px] italic mt-0.5">本周不上</div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
