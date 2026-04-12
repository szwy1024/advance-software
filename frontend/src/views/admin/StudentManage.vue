<script setup>
import UserManagePanel from '@/components/UserManagePanel.vue'

const extraFields = [
  { key: 'student_no', label: '学号', placeholder: '如 2024001' },
  { key: 'grade', label: '年级', placeholder: '如 2024' },
  { key: 'class_name', label: '班级', placeholder: '如 计科1班' },
  { key: 'major', label: '专业', placeholder: '如 计算机科学' },
]
</script>

<template>
  <UserManagePanel target-role="student" role-label="学生" :extra-fields="extraFields" />
</template>
