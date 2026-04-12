<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api/request'

const courses = ref([])
const loading = ref(true)
const keyword = ref('')
const showForm = ref(false)
const editingId = ref(null)
const msg = ref('')

const form = ref({
  course_code: '',
  name: '',
  teacher_id: null,
  day_of_week: 1,
  start_period: 1,
  end_period: 2,
  week_schedule: '1-18',
  epoch_interval: 5,
})

const teachers = ref([])

async function fetchTeachers() {
  try {
    const res = await api.get('/api/users', { params: { role: 'teacher', page_size: 100 } })
    teachers.value = res.data.data.items
  } catch {
    teachers.value = []
  }
}

async function fetchCourses() {
  loading.value = true
  try {
    const params = { page: 1, page_size: 100 }
    if (keyword.value) params.keyword = keyword.value
    const res = await api.get('/api/courses', { params })
    courses.value = res.data.data.items
  } catch {
    courses.value = []
  } finally {
    loading.value = false
  }
}

const dayNames = { 1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日' }

function resetForm() {
  form.value = { course_code: '', name: '', teacher_id: null, day_of_week: 1, start_period: 1, end_period: 2, week_schedule: '1-18', epoch_interval: 5 }
}

function openCreate() {
  resetForm()
  editingId.value = null
  showForm.value = true
}

function openEdit(c) {
  editingId.value = c.id
  form.value = { ...c }
  showForm.value = true
}

async function handleSubmit() {
  msg.value = ''
  try {
    if (editingId.value) {
      const { id, created_at, teacher_name, ...data } = form.value
      await api.put(`/api/courses/${editingId.value}`, data)
      msg.value = '修改成功'
    } else {
      await api.post('/api/courses', form.value)
      msg.value = '创建成功'
    }
    showForm.value = false
    fetchCourses()
  } catch (e) {
    msg.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleDelete(courseId) {
  if (!confirm('确认删除该课程？')) return
  try {
    await api.delete(`/api/courses/${courseId}`)
    fetchCourses()
  } catch (e) {
    msg.value = e.response?.data?.detail || '删除失败'
  }
}

onMounted(() => {
  fetchTeachers()
  fetchCourses()
})
</script>

<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-bold text-gray-800">课程管理</h2>
      <button @click="openCreate" class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
        添加课程
      </button>
    </div>

    <div v-if="msg" class="mb-4 p-3 rounded-lg text-sm"
      :class="msg.includes('失败') || msg.includes('已存在') ? 'bg-red-50 text-red-600' : 'bg-green-50 text-green-600'">
      {{ msg }}
    </div>

    <!-- 搜索 -->
    <div class="flex gap-3 mb-4">
      <input v-model="keyword" @keyup.enter="fetchCourses" placeholder="按课程名搜索..."
        class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
      <button @click="fetchCourses" class="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm hover:bg-gray-200 transition cursor-pointer">搜索</button>
    </div>

    <!-- 创建/编辑表单 -->
    <div v-if="showForm" class="bg-white rounded-xl border border-gray-200 p-6 mb-6">
      <h3 class="text-base font-semibold text-gray-700 mb-4">{{ editingId ? '编辑' : '添加' }}课程</h3>
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="block text-xs text-gray-500 mb-1">课程号</label>
          <input v-model="form.course_code" :disabled="!!editingId"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-100" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">课程名称</label>
          <input v-model="form.name" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">授课教师</label>
          <select v-model="form.teacher_id" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500">
            <option v-for="t in teachers" :key="t.id" :value="t.id">{{ t.name }} ({{ t.staff_no || t.username }})</option>
          </select>
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">星期</label>
          <select v-model="form.day_of_week" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500">
            <option v-for="(name, day) in dayNames" :key="day" :value="Number(day)">{{ name }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">起始节次</label>
          <input v-model.number="form.start_period" type="number" min="1" max="10"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">结束节次</label>
          <input v-model.number="form.end_period" type="number" min="1" max="10"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">上课周次</label>
          <input v-model="form.week_schedule" placeholder="如 1-6,9-18"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">刷新周期(分钟)</label>
          <input v-model.number="form.epoch_interval" type="number" min="5" max="10"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
      </div>
      <div class="flex gap-3 mt-4">
        <button @click="handleSubmit" class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
          {{ editingId ? '保存' : '创建' }}
        </button>
        <button @click="showForm = false" class="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm hover:bg-gray-200 transition cursor-pointer">
          取消
        </button>
      </div>
    </div>

    <!-- 课程列表 -->
    <div v-if="loading" class="text-center py-10 text-gray-400">加载中...</div>

    <table v-else-if="courses.length" class="w-full bg-white rounded-xl border border-gray-200 overflow-hidden">
      <thead class="bg-gray-50">
        <tr>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">课程名</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">课程号</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">教师</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">时间</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">周次</th>
          <th class="text-right px-4 py-3 text-xs font-medium text-gray-500">操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="c in courses" :key="c.id" class="border-t border-gray-100 hover:bg-gray-50">
          <td class="px-4 py-3 text-sm text-gray-800">{{ c.name }}</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ c.course_code }}</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ c.teacher_name || '-' }}</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ dayNames[c.day_of_week] }} 第{{ c.start_period }}-{{ c.end_period }}节</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ c.week_schedule }}</td>
          <td class="px-4 py-3 text-right">
            <button @click="openEdit(c)" class="text-blue-600 text-sm hover:underline cursor-pointer mr-3">编辑</button>
            <button @click="handleDelete(c.id)" class="text-red-600 text-sm hover:underline cursor-pointer">删除</button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-else class="text-center py-10 text-gray-400">暂无课程数据</div>
  </div>
</template>
