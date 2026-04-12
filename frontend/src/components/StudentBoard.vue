<script setup>
import { ref, watch, nextTick } from 'vue'

const props = defineProps({
  onlineCount: Number,
  totalEnrolled: Number,
  chatMessages: Array,
  sendEmoji: Function,
  sendChat: Function,
})

// ---- 表情按钮 ----
const selectedScore = ref(null)

const emojiLabels = [
  { score: 1, label: '完全不懂', emoji: '😵', color: 'bg-red-500 hover:bg-red-600' },
  { score: 2, label: '不太懂', emoji: '😟', color: 'bg-orange-500 hover:bg-orange-600' },
  { score: 3, label: '有点懂', emoji: '😐', color: 'bg-yellow-500 hover:bg-yellow-600' },
  { score: 4, label: '基本懂', emoji: '🙂', color: 'bg-lime-500 hover:bg-lime-600' },
  { score: 5, label: '懂了', emoji: '😊', color: 'bg-green-500 hover:bg-green-600' },
  { score: 6, label: '完全理解', emoji: '🤩', color: 'bg-emerald-500 hover:bg-emerald-600' },
]

function handleEmoji(score) {
  selectedScore.value = score
  props.sendEmoji(score)
}

// ---- 聊天 ----
const chatInput = ref('')
const chatListRef = ref(null)

function handleSendChat() {
  const text = chatInput.value.trim()
  if (!text) return
  props.sendChat(text)
  chatInput.value = ''
}

function scrollChatToBottom() {
  nextTick(() => {
    if (chatListRef.value) {
      chatListRef.value.scrollTop = chatListRef.value.scrollHeight
    }
  })
}

watch(() => props.chatMessages?.length, scrollChatToBottom)
</script>

<template>
  <div class="space-y-4">
    <!-- 在线信息 -->
    <div class="flex gap-3">
      <div class="bg-white rounded-xl border border-gray-200 px-5 py-3 text-center">
        <div class="text-xl font-bold text-blue-600">{{ onlineCount }}</div>
        <div class="text-xs text-gray-400">在线</div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 px-5 py-3 text-center">
        <div class="text-xl font-bold text-gray-600">{{ totalEnrolled }}</div>
        <div class="text-xs text-gray-400">总人数</div>
      </div>
    </div>

    <!-- 表情打分区 -->
    <div class="bg-white rounded-xl border border-gray-200 p-6">
      <h4 class="text-sm font-medium text-gray-700 mb-4">请选择你的理解程度</h4>
      <div class="grid grid-cols-3 gap-3">
        <button v-for="item in emojiLabels" :key="item.score"
          @click="handleEmoji(item.score)"
          class="flex flex-col items-center gap-2 p-4 rounded-xl text-white transition cursor-pointer"
          :class="[
            item.color,
            selectedScore === item.score ? 'ring-4 ring-offset-2 ring-blue-400 scale-105' : 'opacity-90'
          ]">
          <span class="text-3xl">{{ item.emoji }}</span>
          <span class="text-sm font-medium">{{ item.label }}</span>
          <span class="text-xs opacity-80">{{ item.score }}分</span>
        </button>
      </div>
      <p v-if="selectedScore" class="mt-3 text-sm text-gray-500 text-center">
        已发送: {{ emojiLabels[selectedScore - 1].label }} ({{ selectedScore }}分)
      </p>
    </div>

    <!-- 聊天区域 -->
    <div class="bg-white rounded-xl border border-gray-200 flex flex-col" style="height: 320px">
      <div class="px-4 py-3 border-b border-gray-100 text-sm font-medium text-gray-700">讨论区</div>
      <div ref="chatListRef" class="flex-1 overflow-y-auto px-4 py-2 space-y-2">
        <div v-if="!chatMessages?.length" class="text-center text-gray-400 text-sm py-6">暂无消息</div>
        <div v-for="m in chatMessages" :key="m.message_id" class="flex gap-2 text-sm">
          <span class="font-medium shrink-0" :class="m.user_role === 'teacher' ? 'text-blue-600' : 'text-gray-600'">
            {{ m.user_name }}
          </span>
          <span class="text-gray-800 break-all">{{ m.content }}</span>
        </div>
      </div>
      <div class="border-t border-gray-100 p-3 flex gap-2">
        <input v-model="chatInput" @keyup.enter="handleSendChat" placeholder="发送消息..."
          class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500" />
        <button @click="handleSendChat"
          class="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 transition cursor-pointer">
          发送
        </button>
      </div>
    </div>
  </div>
</template>
