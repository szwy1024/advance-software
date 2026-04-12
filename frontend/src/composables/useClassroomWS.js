/**
 * WebSocket 课堂实时通信 composable。
 *
 * 必须在 <script setup> 顶层调用（确保 onBeforeUnmount 注册生效）。
 * 调用后通过 connect(courseId) 建立连接。
 *
 * 用法:
 *   const ws = useClassroomWS()
 *   onMounted(() => { ws.connect(courseId) })
 */
import { ref, onBeforeUnmount } from 'vue'
import { getToken } from '@/stores/auth'

export function useClassroomWS() {
  const connected = ref(false)
  const onlineCount = ref(0)
  const totalEnrolled = ref(0)
  const realtimeStats = ref(null)
  const chatMessages = ref([])
  const historyEpochs = ref([])

  let socket = null

  function connect(courseId) {
    const token = getToken()
    if (!token) return

    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const url = `${proto}://${location.host}/ws/course/${courseId}?token=${token}`
    socket = new WebSocket(url)

    socket.onopen = () => { connected.value = true }
    socket.onclose = () => { connected.value = false }
    socket.onerror = () => { connected.value = false }

    socket.onmessage = (event) => {
      let msg
      try { msg = JSON.parse(event.data) } catch { return }

      const { type, payload } = msg

      if (type === 'online_update') {
        onlineCount.value = payload.online_count ?? 0
        totalEnrolled.value = payload.total_enrolled ?? 0
      } else if (type === 'epoch_realtime_update') {
        realtimeStats.value = payload
        onlineCount.value = payload.online_count ?? onlineCount.value
        totalEnrolled.value = payload.total_enrolled ?? totalEnrolled.value
      } else if (type === 'chat_broadcast') {
        chatMessages.value.push(payload)
      } else if (type === 'epoch_completed') {
        historyEpochs.value.push(payload)
        realtimeStats.value = null
      }
    }
  }

  function disconnect() {
    if (socket) {
      socket.close()
      socket = null
    }
  }

  function sendEmoji(score) {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: 'send_emoji', payload: { score } }))
    }
  }

  function sendChat(content, contentType = 'text') {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: 'send_chat', payload: { content, content_type: contentType } }))
    }
  }

  onBeforeUnmount(() => {
    disconnect()
  })

  return {
    connected,
    onlineCount,
    totalEnrolled,
    realtimeStats,
    chatMessages,
    historyEpochs,
    connect,
    disconnect,
    sendEmoji,
    sendChat,
  }
}
