<script setup>
/**
 * 通用用户管理面板组件。
 * 管理员用来管理教师/学生/管理员，通过 props 配置角色和字段。
 */
import { ref, onMounted } from 'vue'
import api from '@/api/request'

const props = defineProps({
  /** 管理的用户角色: student / teacher / admin */
  targetRole: { type: String, required: true },
  /** 角色中文标签 */
  roleLabel: { type: String, required: true },
  /** 额外字段定义 [{key, label, placeholder}] */
  extraFields: { type: Array, default: () => [] },
})

const users = ref([])
const loading = ref(true)
const keyword = ref('')
const showForm = ref(false)
const editingId = ref(null)
const msg = ref('')

const form = ref({})

function resetForm() {
  form.value = {
    username: '',
    password: '',
    role: props.targetRole,
    name: '',
    age: null,
    gender: '',
    phone: '',
  }
  for (const f of props.extraFields) {
    form.value[f.key] = ''
  }
}

async function fetchUsers() {
  loading.value = true
  try {
    const params = { role: props.targetRole, page: 1, page_size: 100 }
    if (keyword.value) params.keyword = keyword.value
    const res = await api.get('/api/users', { params })
    users.value = res.data.data.items
  } catch {
    users.value = []
  } finally {
    loading.value = false
  }
}

function openCreate() {
  resetForm()
  editingId.value = null
  showForm.value = true
}

function openEdit(user) {
  editingId.value = user.id
  form.value = { ...user, password: '' }
  showForm.value = true
}

async function handleSubmit() {
  msg.value = ''
  try {
    if (editingId.value) {
      const { password, username, role, ...updateData } = form.value
      await api.put(`/api/users/${editingId.value}`, updateData)
      msg.value = '修改成功'
    } else {
      await api.post('/api/users', form.value)
      msg.value = '创建成功'
    }
    showForm.value = false
    fetchUsers()
  } catch (e) {
    msg.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleDelete(userId) {
  if (!confirm('确认删除该用户？')) return
  try {
    await api.delete(`/api/users/${userId}`)
    fetchUsers()
  } catch (e) {
    msg.value = e.response?.data?.detail || '删除失败'
  }
}

onMounted(() => {
  resetForm()
  fetchUsers()
})
</script>

<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-bold text-gray-800">{{ roleLabel }}管理</h2>
      <button @click="openCreate"
        class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
        添加{{ roleLabel }}
      </button>
    </div>

    <div v-if="msg" class="mb-4 p-3 rounded-lg text-sm"
      :class="msg.includes('失败') || msg.includes('已存在') ? 'bg-red-50 text-red-600' : 'bg-green-50 text-green-600'">
      {{ msg }}
    </div>

    <!-- 搜索 -->
    <div class="flex gap-3 mb-4">
      <input v-model="keyword" @keyup.enter="fetchUsers" placeholder="按姓名搜索..."
        class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
      <button @click="fetchUsers" class="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm hover:bg-gray-200 transition cursor-pointer">搜索</button>
    </div>

    <!-- 创建/编辑表单 -->
    <div v-if="showForm" class="bg-white rounded-xl border border-gray-200 p-6 mb-6">
      <h3 class="text-base font-semibold text-gray-700 mb-4">{{ editingId ? '编辑' : '添加' }}{{ roleLabel }}</h3>
      <div class="grid grid-cols-2 gap-3">
        <div v-if="!editingId">
          <label class="block text-xs text-gray-500 mb-1">用户名</label>
          <input v-model="form.username" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div v-if="!editingId">
          <label class="block text-xs text-gray-500 mb-1">初始密码</label>
          <input v-model="form.password" type="password" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">姓名</label>
          <input v-model="form.name" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">年龄</label>
          <input v-model.number="form.age" type="number" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">性别</label>
          <select v-model="form.gender" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500">
            <option value="">未设置</option>
            <option value="male">男</option>
            <option value="female">女</option>
          </select>
        </div>
        <div>
          <label class="block text-xs text-gray-500 mb-1">联系方式</label>
          <input v-model="form.phone" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <!-- 额外字段 -->
        <div v-for="f in extraFields" :key="f.key">
          <label class="block text-xs text-gray-500 mb-1">{{ f.label }}</label>
          <input v-model="form[f.key]" :placeholder="f.placeholder || ''"
            class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
      </div>
      <div class="flex gap-3 mt-4">
        <button @click="handleSubmit"
          class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
          {{ editingId ? '保存' : '创建' }}
        </button>
        <button @click="showForm = false"
          class="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm hover:bg-gray-200 transition cursor-pointer">
          取消
        </button>
      </div>
    </div>

    <!-- 用户列表 -->
    <div v-if="loading" class="text-center py-10 text-gray-400">加载中...</div>

    <table v-else-if="users.length" class="w-full bg-white rounded-xl border border-gray-200 overflow-hidden">
      <thead class="bg-gray-50">
        <tr>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">姓名</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">用户名</th>
          <th v-for="f in extraFields" :key="f.key" class="text-left px-4 py-3 text-xs font-medium text-gray-500">{{ f.label }}</th>
          <th class="text-left px-4 py-3 text-xs font-medium text-gray-500">联系方式</th>
          <th class="text-right px-4 py-3 text-xs font-medium text-gray-500">操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="u in users" :key="u.id" class="border-t border-gray-100 hover:bg-gray-50">
          <td class="px-4 py-3 text-sm text-gray-800">{{ u.name }}</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ u.username }}</td>
          <td v-for="f in extraFields" :key="f.key" class="px-4 py-3 text-sm text-gray-600">{{ u[f.key] || '-' }}</td>
          <td class="px-4 py-3 text-sm text-gray-600">{{ u.phone || '-' }}</td>
          <td class="px-4 py-3 text-right">
            <button @click="openEdit(u)" class="text-blue-600 text-sm hover:underline cursor-pointer mr-3">编辑</button>
            <button @click="handleDelete(u.id)" class="text-red-600 text-sm hover:underline cursor-pointer">删除</button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-else class="text-center py-10 text-gray-400">暂无{{ roleLabel }}数据</div>
  </div>
</template>
