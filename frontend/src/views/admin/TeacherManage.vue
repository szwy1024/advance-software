<script setup>
import UserManagePanel from '@/components/UserManagePanel.vue'

const extraFields = [
  { key: 'staff_no', label: '职工编号', placeholder: '如 T2024001' },
]
</script>

<template>
  <UserManagePanel target-role="teacher" role-label="教师" :extra-fields="extraFields" />
</template>
