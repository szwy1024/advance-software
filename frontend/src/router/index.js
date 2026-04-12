/**
 * Vue Router 配置。
 * - /login 公开页面
 * - 其余页面需要登录（全局前置守卫）
 * - 根据角色自动重定向到对应首页
 */
import { createRouter, createWebHistory } from 'vue-router'
import { isLoggedIn, role } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    children: [
      // ---- 通用 ----
      {
        path: '',
        name: 'Home',
        redirect: () => {
          const r = role.value
          if (r === 'admin') return '/admin/teachers'
          if (r === 'teacher') return '/classroom'
          return '/classroom'
        },
      },
      {
        path: 'classroom',
        name: 'Classroom',
        component: () => import('@/views/ClassroomView.vue'),
        meta: { roles: ['teacher', 'student'] },
      },
      {
        path: 'schedule',
        name: 'Schedule',
        component: () => import('@/views/ScheduleView.vue'),
        meta: { roles: ['teacher', 'student'] },
      },
      {
        path: 'settings',
        name: 'Settings',
        component: () => import('@/views/SettingsView.vue'),
      },

      // ---- 学生专属 ----
      {
        path: 'enroll',
        name: 'Enroll',
        component: () => import('@/views/EnrollView.vue'),
        meta: { roles: ['student'] },
      },

      // ---- 教师专属 ----
      {
        path: 'export',
        name: 'Export',
        component: () => import('@/views/ExportView.vue'),
        meta: { roles: ['teacher'] },
      },

      // ---- 管理员 ----
      {
        path: 'admin/teachers',
        name: 'AdminTeachers',
        component: () => import('@/views/admin/TeacherManage.vue'),
        meta: { roles: ['admin'] },
      },
      {
        path: 'admin/students',
        name: 'AdminStudents',
        component: () => import('@/views/admin/StudentManage.vue'),
        meta: { roles: ['admin'] },
      },
      {
        path: 'admin/courses',
        name: 'AdminCourses',
        component: () => import('@/views/admin/CourseManage.vue'),
        meta: { roles: ['admin'] },
      },
      {
        path: 'admin/admins',
        name: 'AdminAdmins',
        component: () => import('@/views/admin/AdminManage.vue'),
        meta: { roles: ['admin'] },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 全局前置守卫
router.beforeEach((to) => {
  // 公开页面直接放行
  if (to.meta.public) return true

  // 未登录 → 跳转登录
  if (!isLoggedIn.value) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }

  // 角色权限检查
  const allowedRoles = to.meta.roles
  if (allowedRoles && !allowedRoles.includes(role.value)) {
    // 无权限 → 重定向到首页
    return { name: 'Home' }
  }

  return true
})

export default router
