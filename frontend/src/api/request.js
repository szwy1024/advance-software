/**
 * Axios 实例封装。
 * - Request 拦截器：自动注入 Authorization: Bearer <token>
 * - Response 拦截器：捕获 401，清除 token 并跳转 /login
 */
import axios from 'axios'
import { getToken, clearAuth } from '@/stores/auth'

const api = axios.create({
  baseURL: '',
  timeout: 10000,
})

// ---- Request 拦截器 ----
api.interceptors.request.use(
  (config) => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error),
)

// ---- Response 拦截器 ----
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      clearAuth()
      // 避免在 /login 页面重复跳转
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

export default api
