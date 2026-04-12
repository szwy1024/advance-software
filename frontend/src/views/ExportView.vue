<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api/request'

const courses = ref([])
const selectedCourse = ref(null)
const selectedDate = ref(new Date().toISOString().split('T')[0])
const loading = ref(false)
const msg = ref('')

onMounted(async () => {
  try {
    // 教师查看自己教的课程（通过课表接口获取）
    const res = await api.get('/api/courses/schedule/week', { params: { week: 1 } })
    courses.value = res.data.data.items
    if (courses.value.length > 0) {
      selectedCourse.value = courses.value[0].course_id
    }
  } catch {
    courses.value = []
  }
})

async function handleExport() {
  if (!selectedCourse.value) return
  loading.value = true
  msg.value = ''
  try {
    const res = await api.get(`/api/courses/${selectedCourse.value}/export`, {
      params: { date: selectedDate.value },
      responseType: 'blob',
    })
    // 触发浏览器下载
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const a = document.createElement('a')
    a.href = url
    const course = courses.value.find(c => c.course_id === selectedCourse.value)
    a.download = `${course?.name || '学情统计'}_${selectedDate.value}.xlsx`
    a.click()
    window.URL.revokeObjectURL(url)
    msg.value = '导出成功'
  } catch (e) {
    // blob 模式下错误响应也是 Blob，需解析出 JSON detail
    if (e.response?.data instanceof Blob) {
      try {
        const text = await e.response.data.text()
        const json = JSON.parse(text)
        msg.value = json.detail || '导出失败'
      } catch {
        msg.value = '导出失败'
      }
    } else {
      msg.value = e.response?.data?.detail || '导出失败'
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="max-w-xl">
    <h2 class="text-xl font-bold text-gray-800 mb-6">导出学情报告</h2>

    <div class="bg-white rounded-xl border border-gray-200 p-6">
      <div class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">选择课程</label>
          <select v-model="selectedCourse"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500">
            <option v-for="c in courses" :key="c.course_id" :value="c.course_id">
              {{ c.name }} ({{ c.course_code }})
            </option>
          </select>
        </div>
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">上课日期</label>
          <input v-model="selectedDate" type="date"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
      </div>

      <div v-if="msg" class="mt-3 text-sm" :class="msg.includes('失败') ? 'text-red-500' : 'text-green-600'">{{ msg }}</div>

      <button @click="handleExport" :disabled="loading || !selectedCourse"
        class="mt-4 px-6 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition cursor-pointer">
        {{ loading ? '导出中...' : '导出 Excel' }}
      </button>
    </div>
  </div>
</template>
