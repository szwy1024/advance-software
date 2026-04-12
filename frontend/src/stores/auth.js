/**
 * 认证状态管理（轻量级，不依赖 Pinia）。
 * 提供 token / user / role 的读写，以及登录/登出方法。
 */
import { reactive, computed } from 'vue'
import api from '@/api/request'

const state = reactive({
  token: localStorage.getItem('token') || '',
  user: JSON.parse(localStorage.getItem('user') || 'null'),
})

/** 当前用户角色 */
export const role = computed(() => state.user?.role || '')

/** 当前用户信息 */
export const user = computed(() => state.user)

/** 是否已登录 */
export const isLoggedIn = computed(() => !!state.token)

/** 获取 token */
export function getToken() {
  return state.token
}

/** 设置 token + user（登录成功后调用） */
export function setAuth(token, user) {
  state.token = token
  state.user = user
  localStorage.setItem('token', token)
  localStorage.setItem('user', JSON.stringify(user))
}

/** 清除认证状态（登出或 401 时调用） */
export function clearAuth() {
  state.token = ''
  state.user = null
  localStorage.removeItem('token')
  localStorage.removeItem('user')
}

/** 从后端刷新当前用户信息 */
export async function fetchMe() {
  const res = await api.get('/api/users/me')
  if (res.data?.data) {
    state.user = res.data.data
    localStorage.setItem('user', JSON.stringify(state.user))
  }
}
