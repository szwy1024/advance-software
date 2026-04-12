<script setup>
import UserManagePanel from '@/components/UserManagePanel.vue'

const extraFields = [
  { key: 'staff_no', label: '职工编号', placeholder: '如 A0002' },
]
</script>

<template>
  <UserManagePanel target-role="admin" role-label="管理员" :extra-fields="extraFields" />
</template>
