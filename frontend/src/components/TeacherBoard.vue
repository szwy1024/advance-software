<script setup>
import { shallowRef, watch, onMounted, onBeforeUnmount, nextTick, ref } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  realtimeStats: Object,
  chatMessages: Array,
  historyEpochs: Array,
  onlineCount: Number,
  totalEnrolled: Number,
  sendChat: Function,
})

// ---- ECharts 实例 (必须 shallowRef) ----
const barChart = shallowRef(null)
const pieChart = shallowRef(null)
const barRef = ref(null)  // DOM ref
const pieRef = ref(null)  // DOM ref

// ---- 历史时段 ECharts 实例池 ----
const historyCharts = ref([]) // { epoch, chart }[]
const historyContainerRef = ref(null)

// ---- 聊天输入 ----
const chatInput = ref('')
const chatListRef = ref(null)

function handleSendChat() {
  const text = chatInput.value.trim()
  if (!text) return
  props.sendChat(text)
  chatInput.value = ''
}

// ---- 自动滚动到底部 ----
function scrollChatToBottom() {
  nextTick(() => {
    if (chatListRef.value) {
      chatListRef.value.scrollTop = chatListRef.value.scrollHeight
    }
  })
}

watch(() => props.chatMessages?.length, scrollChatToBottom)

// ---- 颜色和标签（6分共用） ----
const scoreLabels = ['1分 完全不懂', '2分 不太懂', '3分 有点懂', '4分 基本懂', '5分 懂了', '6分 完全理解']
const scoreColors = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#3b82f6', '#6366f1']

// ---- 柱状图 Option ----
function getBarOption(dist) {
  const data = [1, 2, 3, 4, 5, 6].map((k) => ({
    value: dist?.[String(k)] ?? 0,
    itemStyle: { color: scoreColors[k - 1] },
  }))
  return {
    tooltip: { trigger: 'axis', formatter: (params) => {
      const p = params[0]
      return `${p.name}<br/>${scoreLabels[p.dataIndex]}：<b>${p.value}</b> 人`
    }},
    grid: { top: 30, bottom: 30, left: 40, right: 10 },
    xAxis: { type: 'category', data: ['1分', '2分', '3分', '4分', '5分', '6分'] },
    yAxis: { type: 'value', minInterval: 1 },
    series: [{ type: 'bar', data, barWidth: '50%' }],
  }
}

// ---- 饼图 Option（6段详细分布） ----
function getPieOption(dist) {
  const data = [1, 2, 3, 4, 5, 6].map((k) => ({
    value: dist?.[String(k)] ?? 0,
    name: scoreLabels[k - 1],
    itemStyle: { color: scoreColors[k - 1] },
  }))
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人 ({d}%)' },
    legend: { bottom: 0, textStyle: { fontSize: 10 } },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      center: ['50%', '42%'],
      data,
      label: { formatter: '{d}%', fontSize: 10 },
      emphasis: {
        label: { show: true, fontSize: 12, fontWeight: 'bold', formatter: '{b}\n{c} 人 ({d}%)' },
      },
    }],
  }
}

// ---- 历史时段微型饼图 ----
function getMiniPieOption(dist) {
  const data = [1, 2, 3, 4, 5, 6].map((k) => ({
    value: dist?.[String(k)] ?? 0,
    name: scoreLabels[k - 1],
    itemStyle: { color: scoreColors[k - 1] },
  }))
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人 ({d}%)', confine: true },
    series: [{
      type: 'pie',
      radius: ['30%', '70%'],
      center: ['50%', '50%'],
      data,
      label: { show: false },
      emphasis: {
        label: { show: true, fontSize: 10, formatter: '{d}%' },
      },
    }],
  }
}

// ---- 初始化主图表 ----
function initCharts() {
  if (barRef.value && !barChart.value) {
    barChart.value = echarts.init(barRef.value)
    barChart.value.setOption(getBarOption(props.realtimeStats?.score_distribution ?? null))
  }
  if (pieRef.value && !pieChart.value) {
    pieChart.value = echarts.init(pieRef.value)
    pieChart.value.setOption(getPieOption(props.realtimeStats?.score_distribution ?? null))
  }
}

// ---- 渲染历史时段微型图表 ----
function renderHistoryCharts() {
  nextTick(() => {
    if (!historyContainerRef.value) return
    const containers = historyContainerRef.value.querySelectorAll('.history-mini-chart')

    // 清理旧实例
    for (const item of historyCharts.value) {
      item.chart?.dispose()
    }
    historyCharts.value = []

    containers.forEach((el, i) => {
      const ep = props.historyEpochs?.[i]
      if (!ep) return
      const chart = echarts.init(el)
      chart.setOption(getMiniPieOption(ep.score_distribution))
      historyCharts.value.push({ epoch: ep.epoch_number, chart })
    })
  })
}

// ---- 监听 realtimeStats 变化 → 更新主图表 ----
watch(
  () => props.realtimeStats,
  (stats) => {
    const dist = stats?.score_distribution ?? null
    if (barChart.value) barChart.value.setOption(getBarOption(dist))
    if (pieChart.value) pieChart.value.setOption(getPieOption(dist))
  },
  { deep: true }
)

// ---- 监听 historyEpochs 变化 → 渲染微型图表 ----
watch(() => props.historyEpochs?.length, renderHistoryCharts)

// ---- resize 处理 ----
function handleResize() {
  barChart.value?.resize()
  pieChart.value?.resize()
  for (const item of historyCharts.value) {
    item.chart?.resize()
  }
}

onMounted(() => {
  nextTick(() => {
    initCharts()
    renderHistoryCharts()
  })
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  barChart.value?.dispose()
  pieChart.value?.dispose()
  barChart.value = null
  pieChart.value = null
  for (const item of historyCharts.value) {
    item.chart?.dispose()
  }
  historyCharts.value = []
})
</script>

<template>
  <div class="space-y-4">
    <!-- 实时统计数字面板 -->
    <div class="grid grid-cols-4 gap-3">
      <div class="bg-white rounded-xl border border-gray-200 p-4 text-center">
        <div class="text-2xl font-bold text-blue-600">{{ onlineCount }}</div>
        <div class="text-xs text-gray-400 mt-1">在线人数</div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4 text-center">
        <div class="text-2xl font-bold text-gray-600">{{ totalEnrolled }}</div>
        <div class="text-xs text-gray-400 mt-1">选课总人数</div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4 text-center">
        <div class="text-2xl font-bold text-green-600">{{ realtimeStats?.avg_score?.toFixed(2) ?? '-' }}</div>
        <div class="text-xs text-gray-400 mt-1">平均分</div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4 text-center">
        <div class="text-2xl font-bold text-orange-600">{{ realtimeStats?.variance?.toFixed(2) ?? '-' }}</div>
        <div class="text-xs text-gray-400 mt-1">方差</div>
      </div>
    </div>

    <!-- 跃迁统计 -->
    <div class="grid grid-cols-2 gap-3">
      <div class="bg-white rounded-xl border border-gray-200 p-4 flex items-center gap-3">
        <div class="w-10 h-10 rounded-full bg-green-50 flex items-center justify-center text-green-600 text-lg font-bold">
          {{ realtimeStats?.understand_gain ?? 0 }}
        </div>
        <div>
          <div class="text-sm font-medium text-gray-700">有收获</div>
          <div class="text-xs text-gray-400">相比上个时段，从低分(1-3)提升到高分(4-6)的学生</div>
        </div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4 flex items-center gap-3">
        <div class="w-10 h-10 rounded-full bg-red-50 flex items-center justify-center text-red-600 text-lg font-bold">
          {{ realtimeStats?.understand_loss ?? 0 }}
        </div>
        <div>
          <div class="text-sm font-medium text-gray-700">开始听不懂了</div>
          <div class="text-xs text-gray-400">相比上个时段，从高分(4-6)降至低分(1-3)的学生</div>
        </div>
      </div>
    </div>

    <!-- ECharts 图表区域 -->
    <div class="grid grid-cols-2 gap-4">
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <h4 class="text-sm font-medium text-gray-700 mb-2">分数分布</h4>
        <div ref="barRef" class="w-full h-64"></div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <h4 class="text-sm font-medium text-gray-700 mb-2">理解程度比例</h4>
        <div ref="pieRef" class="w-full h-64"></div>
      </div>
    </div>

    <!-- 聊天区 + 当前 Epoch 并排 -->
    <div class="grid grid-cols-3 gap-4">
      <!-- 聊天区域 (左 2/3) -->
      <div class="col-span-2 bg-white rounded-xl border border-gray-200 flex flex-col" style="height: 320px">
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

      <!-- 当前 Epoch 信息 (右 1/3) -->
      <div class="bg-white rounded-xl border border-gray-200 p-4 flex flex-col" style="height: 320px">
        <h4 class="text-sm font-medium text-gray-700 mb-3">当前时段</h4>
        <div class="flex-1 flex items-center justify-center">
          <div v-if="realtimeStats" class="text-center">
            <div class="text-4xl font-bold text-blue-600 mb-2">Epoch {{ realtimeStats.epoch_number }}</div>
            <div class="text-sm text-gray-500">参与人数: {{ realtimeStats.participant_count ?? 0 }}</div>
          </div>
          <div v-else class="text-gray-400 text-sm">等待数据...</div>
        </div>
      </div>
    </div>

    <!-- 历史 Timeline -->
    <div class="bg-white rounded-xl border border-gray-200 p-4">
      <h4 class="text-sm font-medium text-gray-700 mb-3">历史时段</h4>
      <div v-if="!historyEpochs?.length" class="text-center text-gray-400 text-sm py-4">暂无历史数据</div>
      <div v-else ref="historyContainerRef" class="flex gap-3 overflow-x-auto pb-2">
        <div v-for="ep in historyEpochs" :key="ep.epoch_number"
          class="shrink-0 w-56 bg-gray-50 rounded-lg border border-gray-200 p-3">
          <div class="text-xs font-medium text-gray-600 mb-1">Epoch {{ ep.epoch_number }}</div>
          <div class="grid grid-cols-2 gap-1 text-xs">
            <div>
              <span class="text-gray-500">均分:</span>
              <span class="font-medium text-blue-600">{{ ep.avg_score?.toFixed(2) ?? '-' }}</span>
            </div>
            <div>
              <span class="text-gray-500">方差:</span>
              <span class="font-medium text-orange-600">{{ ep.variance?.toFixed(2) ?? '-' }}</span>
            </div>
            <div>
              <span class="text-gray-500">人数:</span>
              <span class="font-medium">{{ ep.participant_count ?? 0 }}</span>
            </div>
            <div>
              <span class="text-gray-500">变懂:</span>
              <span class="font-medium text-green-600">+{{ ep.understand_gain ?? 0 }}</span>
            </div>
          </div>
          <!-- 微型饼图（鼠标悬浮显示各分数人数） -->
          <div class="history-mini-chart w-full h-28 mt-1"></div>
        </div>
      </div>
    </div>
  </div>
</template>
