<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import api from '@/api/request'
import { setAuth } from '@/stores/auth'

const router = useRouter()
const route = useRoute()

const username = ref('')
const password = ref('')
const phone = ref('')
const smsCode = ref('')
const loading = ref(false)
const error = ref('')
const loginMode = ref('password') // password | sms

/** 密码登录 */
async function handlePasswordLogin() {
  error.value = ''
  loading.value = true
  try {
    const res = await api.post('/api/auth/login', {
      username: username.value,
      password: password.value,
    })
    const { token, user } = res.data.data
    setAuth(token, user)
    router.push(route.query.redirect || '/')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}

/** 发送短信验证码 */
async function handleSendSms() {
  try {
    const res = await api.post('/api/auth/sms/send', { phone: phone.value })
    error.value = ''
    alert(res.data.msg)
  } catch (e) {
    error.value = e.response?.data?.detail || '发送失败'
  }
}

/** 短信验证码登录 */
async function handleSmsLogin() {
  error.value = ''
  loading.value = true
  try {
    const res = await api.post('/api/auth/login/sms', {
      phone: phone.value,
      code: smsCode.value,
    })
    const { token, user } = res.data.data
    setAuth(token, user)
    router.push(route.query.redirect || '/')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}

/** 第三方 Mock 登录 */
async function handleThirdParty(provider) {
  error.value = ''
  loading.value = true
  try {
    const res = await api.post(`/api/auth/login/${provider}`, { code: 'mock_code' })
    const { token, user } = res.data.data
    setAuth(token, user)
    router.push(route.query.redirect || '/')
  } catch (e) {
    error.value = e.response?.data?.detail || `${provider} 登录失败（需先绑定账号）`
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
    <div class="bg-white rounded-2xl shadow-xl w-full max-w-md p-8">
      <!-- 标题 -->
      <div class="text-center mb-8">
        <h1 class="text-2xl font-bold text-gray-800">课堂学情监控系统</h1>
        <p class="text-sm text-gray-500 mt-2">请登录以继续</p>
      </div>

      <!-- 登录模式切换 -->
      <div class="flex mb-6 bg-gray-100 rounded-lg p-1">
        <button
          @click="loginMode = 'password'"
          :class="loginMode === 'password' ? 'bg-white shadow text-blue-600' : 'text-gray-500'"
          class="flex-1 py-2 text-sm font-medium rounded-md transition-all cursor-pointer"
        >
          密码登录
        </button>
        <button
          @click="loginMode = 'sms'"
          :class="loginMode === 'sms' ? 'bg-white shadow text-blue-600' : 'text-gray-500'"
          class="flex-1 py-2 text-sm font-medium rounded-md transition-all cursor-pointer"
        >
          短信登录
        </button>
      </div>

      <!-- 错误提示 -->
      <div v-if="error" class="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-600">
        {{ error }}
      </div>

      <!-- 密码登录表单 -->
      <form v-if="loginMode === 'password'" @submit.prevent="handlePasswordLogin" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">用户名</label>
          <input
            v-model="username"
            type="text"
            required
            class="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            placeholder="请输入用户名"
          />
        </div>
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">密码</label>
          <input
            v-model="password"
            type="password"
            required
            class="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            placeholder="请输入密码"
          />
        </div>
        <button
          type="submit"
          :disabled="loading"
          class="w-full py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition cursor-pointer"
        >
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>

      <!-- 短信登录表单 -->
      <form v-else @submit.prevent="handleSmsLogin" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">手机号</label>
          <input
            v-model="phone"
            type="tel"
            required
            class="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            placeholder="请输入手机号"
          />
        </div>
        <div class="flex gap-3">
          <input
            v-model="smsCode"
            type="text"
            required
            class="flex-1 px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            placeholder="验证码"
          />
          <button
            type="button"
            @click="handleSendSms"
            class="px-4 py-2.5 bg-gray-100 text-gray-700 rounded-lg text-sm hover:bg-gray-200 transition whitespace-nowrap cursor-pointer"
          >
            发送验证码
          </button>
        </div>
        <button
          type="submit"
          :disabled="loading"
          class="w-full py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition cursor-pointer"
        >
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>

      <!-- 分割线 -->
      <div class="flex items-center my-6">
        <div class="flex-1 h-px bg-gray-200"></div>
        <span class="px-3 text-xs text-gray-400">第三方登录</span>
        <div class="flex-1 h-px bg-gray-200"></div>
      </div>

      <!-- 第三方登录 Mock -->
      <div class="flex gap-3">
        <button
          @click="handleThirdParty('wechat')"
          class="flex-1 py-2.5 border border-gray-300 rounded-lg text-sm text-gray-700 hover:bg-gray-50 transition flex items-center justify-center gap-2 cursor-pointer"
        >
          <span class="text-green-500 text-lg">&#x1F4AC;</span>
          微信登录
        </button>
        <button
          @click="handleThirdParty('qq')"
          class="flex-1 py-2.5 border border-gray-300 rounded-lg text-sm text-gray-700 hover:bg-gray-50 transition flex items-center justify-center gap-2 cursor-pointer"
        >
          <span class="text-blue-500 text-lg">&#x1F427;</span>
          QQ登录
        </button>
      </div>
    </div>
  </div>
</template>
