<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { user, role, clearAuth } from '@/stores/auth'

const router = useRouter()

/** 根据角色动态生成侧边栏菜单 */
const menuItems = computed(() => {
  const r = role.value
  if (r === 'admin') {
    return [
      { label: '教师管理', path: '/admin/teachers', icon: '👨‍🏫' },
      { label: '学生管理', path: '/admin/students', icon: '👨‍🎓' },
      { label: '课程管理', path: '/admin/courses', icon: '📚' },
      { label: '管理员管理', path: '/admin/admins', icon: '🔧' },
      { label: '设置', path: '/settings', icon: '⚙️' },
    ]
  }
  if (r === 'teacher') {
    return [
      { label: '课堂', path: '/classroom', icon: '🏫' },
      { label: '查看课表', path: '/schedule', icon: '📅' },
      { label: '导出', path: '/export', icon: '📊' },
      { label: '设置', path: '/settings', icon: '⚙️' },
    ]
  }
  // student
  return [
    { label: '课堂', path: '/classroom', icon: '🏫' },
    { label: '选课', path: '/enroll', icon: '📝' },
    { label: '查看课表', path: '/schedule', icon: '📅' },
    { label: '设置', path: '/settings', icon: '⚙️' },
  ]
})

const roleLabel = computed(() => {
  const map = { admin: '管理员', teacher: '教师', student: '学生' }
  return map[role.value] || ''
})

function logout() {
  clearAuth()
  router.push('/login')
}
</script>

<template>
  <div class="flex h-screen bg-gray-50">
    <!-- 左侧边栏 -->
    <aside class="w-56 bg-white border-r border-gray-200 flex flex-col shadow-sm">
      <!-- Logo / 标题 -->
      <div class="h-16 flex items-center justify-center border-b border-gray-200">
        <h1 class="text-lg font-bold text-gray-800">课堂学情监控</h1>
      </div>

      <!-- 导航菜单 -->
      <nav class="flex-1 py-4 overflow-y-auto">
        <router-link
          v-for="item in menuItems"
          :key="item.path"
          :to="item.path"
          class="flex items-center gap-3 mx-3 px-3 py-2.5 rounded-lg text-sm text-gray-600 hover:bg-gray-100 hover:text-gray-900 transition-colors"
          active-class="!bg-blue-50 !text-blue-700 font-medium"
        >
          <span class="text-base">{{ item.icon }}</span>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <!-- 退出按钮 -->
      <div class="p-3 border-t border-gray-200">
        <button
          @click="logout"
          class="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-red-600 hover:bg-red-50 transition-colors cursor-pointer"
        >
          <span class="text-base">🚪</span>
          <span>退出</span>
        </button>
      </div>
    </aside>

    <!-- 右侧主区域 -->
    <div class="flex-1 flex flex-col min-w-0">
      <!-- 顶部栏 -->
      <header class="h-16 bg-white border-b border-gray-200 flex items-center justify-between px-6 shadow-sm">
        <div></div>
        <div class="flex items-center gap-4">
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
            {{ roleLabel }}
          </span>
          <span class="text-sm text-gray-700">{{ user?.name || '' }}</span>
        </div>
      </header>

      <!-- 内容区域 -->
      <main class="flex-1 overflow-auto p-6">
        <router-view />
      </main>
    </div>
  </div>
</template>
