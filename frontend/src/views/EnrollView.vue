<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api/request'

const courses = ref([])
const keyword = ref('')
const loading = ref(true)
const msg = ref('')

const dayNames = { 1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日' }

async function fetchCourses() {
  loading.value = true
  try {
    const params = { page: 1, page_size: 50 }
    if (keyword.value) params.keyword = keyword.value
    const res = await api.get('/api/courses/available', { params })
    courses.value = res.data.data.items
  } catch {
    courses.value = []
  } finally {
    loading.value = false
  }
}

async function enroll(courseId, courseName) {
  msg.value = ''
  try {
    await api.post(`/api/courses/${courseId}/enroll`)
    msg.value = `已成功选修「${courseName}」`
  } catch (e) {
    msg.value = e.response?.data?.detail || '选课失败'
  }
}

onMounted(fetchCourses)
</script>

<template>
  <div>
    <h2 class="text-xl font-bold text-gray-800 mb-6">选课</h2>

    <div v-if="msg" class="mb-4 p-3 rounded-lg text-sm"
      :class="msg.includes('失败') || msg.includes('冲突') ? 'bg-red-50 text-red-600' : 'bg-green-50 text-green-600'">
      {{ msg }}
    </div>

    <!-- 搜索 -->
    <div class="flex gap-3 mb-6">
      <input v-model="keyword" @keyup.enter="fetchCourses" placeholder="按课程名搜索..."
        class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
      <button @click="fetchCourses" class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
        搜索
      </button>
    </div>

    <div v-if="loading" class="text-center py-10 text-gray-400">加载中...</div>

    <div v-else-if="courses.length === 0" class="text-center py-10 text-gray-400">暂无可选课程</div>

    <!-- 课程列表 -->
    <div v-else class="space-y-3">
      <div v-for="c in courses" :key="c.id"
        class="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
        <div>
          <div class="font-medium text-gray-800">{{ c.name }}</div>
          <div class="text-xs text-gray-500 mt-1">
            {{ c.course_code }} · {{ c.teacher_name || '未知教师' }} · {{ dayNames[c.day_of_week] }} 第{{ c.start_period }}-{{ c.end_period }}节 · {{ c.week_schedule }}周
          </div>
        </div>
        <button @click="enroll(c.id, c.name)"
          class="px-4 py-1.5 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition whitespace-nowrap cursor-pointer">
          选课
        </button>
      </div>
    </div>
  </div>
</template>
