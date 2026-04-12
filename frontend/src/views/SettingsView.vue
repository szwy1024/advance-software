<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api/request'
import { user, fetchMe } from '@/stores/auth'

const form = ref({ name: '', phone: '', age: null, gender: '' })
const passwordForm = ref({ old_password: '', new_password: '' })
const msg = ref('')
const pwdMsg = ref('')

onMounted(() => {
  if (user.value) {
    form.value = {
      name: user.value.name || '',
      phone: user.value.phone || '',
      age: user.value.age,
      gender: user.value.gender || '',
    }
  }
})

async function saveProfile() {
  msg.value = ''
  try {
    await api.put('/api/users/me', form.value)
    await fetchMe()
    msg.value = '个人信息已更新'
  } catch (e) {
    msg.value = e.response?.data?.detail || '更新失败'
  }
}

async function changePassword() {
  pwdMsg.value = ''
  try {
    await api.put('/api/auth/password', passwordForm.value)
    pwdMsg.value = '密码修改成功'
    passwordForm.value = { old_password: '', new_password: '' }
  } catch (e) {
    pwdMsg.value = e.response?.data?.detail || '修改失败'
  }
}
</script>

<template>
  <div class="max-w-xl">
    <h2 class="text-xl font-bold text-gray-800 mb-6">个人设置</h2>

    <!-- 个人信息 -->
    <div class="bg-white rounded-xl border border-gray-200 p-6 mb-6">
      <h3 class="text-base font-semibold text-gray-700 mb-4">个人信息</h3>
      <div class="space-y-3">
        <div>
          <label class="block text-sm text-gray-600 mb-1">姓名</label>
          <input v-model="form.name" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-sm text-gray-600 mb-1">手机号</label>
          <input v-model="form.phone" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div class="flex gap-3">
          <div class="flex-1">
            <label class="block text-sm text-gray-600 mb-1">年龄</label>
            <input v-model.number="form.age" type="number" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
          </div>
          <div class="flex-1">
            <label class="block text-sm text-gray-600 mb-1">性别</label>
            <select v-model="form.gender" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500">
              <option value="">未设置</option>
              <option value="male">男</option>
              <option value="female">女</option>
            </select>
          </div>
        </div>
      </div>
      <div v-if="msg" class="mt-3 text-sm" :class="msg.includes('失败') ? 'text-red-500' : 'text-green-600'">{{ msg }}</div>
      <button @click="saveProfile" class="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
        保存
      </button>
    </div>

    <!-- 修改密码 -->
    <div class="bg-white rounded-xl border border-gray-200 p-6">
      <h3 class="text-base font-semibold text-gray-700 mb-4">修改密码</h3>
      <div class="space-y-3">
        <div>
          <label class="block text-sm text-gray-600 mb-1">旧密码</label>
          <input v-model="passwordForm.old_password" type="password" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
        <div>
          <label class="block text-sm text-gray-600 mb-1">新密码</label>
          <input v-model="passwordForm.new_password" type="password" class="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        </div>
      </div>
      <div v-if="pwdMsg" class="mt-3 text-sm" :class="pwdMsg.includes('失败') ? 'text-red-500' : 'text-green-600'">{{ pwdMsg }}</div>
      <button @click="changePassword" class="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
        修改密码
      </button>
    </div>
  </div>
</template>
