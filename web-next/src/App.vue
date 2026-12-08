<template>
  <el-container class="app-shell">
    <el-header class="app-header">
      <div class="brand">采购下单系统 <span class="inst-badge" :title="badgeTitle">{{ badge }}</span></div>
      <el-menu mode="horizontal" :ellipsis="false" :default-active="$route.path" router class="app-nav">
        <el-menu-item index="/">下单</el-menu-item>
        <el-menu-item index="/contract">＋主合同（新签 / 续签）</el-menu-item>
      </el-menu>
    </el-header>
    <div class="app-stats">
      <span>产品库 {{ stats.products }}</span><span class="dot">·</span>
      <span>供应商 {{ stats.suppliers }}</span><span class="dot">·</span>
      <span>合同台账 {{ stats.contracts }}</span><span class="dot">·</span>
      <span>数据更新 {{ stats.updated || '—' }}</span>
    </div>
    <el-main>
      <router-view />
    </el-main>
    <el-footer class="app-footer">
      <span>v{{ info.version || '—' }}</span>
      <span class="dot">·</span>
      <span class="dir" title="点击复制数据目录" @click="copyDataDir">数据目录：{{ info.data_dir || '—' }}</span>
      <span class="dot">·</span>
      <el-button v-if="!stopped" link type="danger" size="small" :loading="stopping" @click="shutdown">关闭系统</el-button>
      <span v-else class="stopped">系统已关闭，可以关掉本窗口</span>
    </el-footer>
  </el-container>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

const info = reactive({ version: '', data_dir: '' })
const stats = reactive({ products: 0, suppliers: 0, contracts: 0, updated: '' })
const badge = ref('')
const badgeTitle = ref('当前网页由本机这份系统提供')
const stopping = ref(false)
const stopped = ref(false)
let aliveSource: EventSource | null = null

onMounted(async () => {
  try {
    const t = await (await fetch('/__ping', { cache: 'no-store' })).text()
    const p = String(t || '').split('|')
    if (p[0] === 'pong') {
      const dir = String(p[1] || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop()
      badge.value = '● ' + (p[2] ? '新版 ' + p[2] : '旧版') + (dir ? ' · ' + dir : '')
      badgeTitle.value = `版本：${p[2] || '未知'}\n目录：${p[1] || '未上报'}`
    }
  } catch {
    /* 徽标失败不影响使用 */
  }
  try {
    const [pr, su, fresh] = await Promise.all([
      fetch('/api/products?limit=1', { cache: 'no-store' }).then((r) => r.json()),
      fetch('/api/suppliers?limit=1', { cache: 'no-store' }).then((r) => r.json()),
      fetch('/api/system/freshness', { cache: 'no-store' }).then((r) => r.json()),
    ])
    stats.products = pr.total || 0
    stats.suppliers = su.total || 0
    stats.contracts = fresh.contract_records || 0
    stats.updated = String(fresh.data_updated_at || '').slice(0, 10)
  } catch {
    /* 统计失败时保持 0 */
  }
  try {
    const r = await fetch('/api/system/info', { cache: 'no-store' })
    const j = await r.json()
    info.version = j.version || ''
    info.data_dir = j.data_dir || ''
  } catch {
    /* 后端未就绪时不显示页脚信息 */
  }
  // 页面在线心跳：页面关掉约 6 秒后服务自动退出（一键更新中不退出）
  try {
    if (location.protocol === 'http:' || location.protocol === 'https:') {
      const cid = 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
      const es = new EventSource('/__alive?id=' + cid)
      aliveSource = es
      const bye = () => {
        try {
          const url = '/__bye?id=' + cid + '&t=' + Date.now()
          if (navigator.sendBeacon) navigator.sendBeacon(url)
        } catch {
          /* 忽略 */
        }
        try { es.close() } catch { /* 忽略 */ }
      }
      window.addEventListener('pagehide', bye)
    }
  } catch {
    /* 心跳失败不影响页面 */
  }
})

async function copyDataDir() {
  try {
    await navigator.clipboard.writeText(info.data_dir)
  } catch {
    /* 剪贴板不可用就忽略 */
  }
}

// 手动关闭：点一下后端立刻退出（不用等窗口关掉后的 6 秒）
async function shutdown() {
  if (stopping.value || stopped.value) return
  try {
    const st = await fetch('/api/sync_status', { cache: 'no-store' }).then((r) => r.json())
    if (st?.data?.state === 'running' && !window.confirm('正在一键更新数据，现在关闭会中断这次导入。确定关闭系统？')) {
      return
    }
  } catch {
    /* 读不到状态就按直接关闭处理 */
  }
  stopping.value = true
  try {
    await fetch('/__stop', { method: 'POST', cache: 'no-store' })
  } catch {
    /* 服务可能已经停了 */
  }
  try {
    aliveSource?.close()
  } catch {
    /* 忽略 */
  }
  stopping.value = false
  stopped.value = true
  try {
    window.close()
  } catch {
    /* 浏览器不让脚本关窗就留给用户手动关 */
  }
}
</script>

<style>
html,
body,
#app {
  height: 100%;
  margin: 0;
}

.app-shell {
  min-height: 100%;
}

.app-header {
  display: flex;
  align-items: center;
  gap: 24px;
  background: #1f3a5f;
  color: #fff;
}

.brand {
  font-size: 18px;
  font-weight: 600;
  white-space: nowrap;
}

.inst-badge {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 400;
  color: #dcebff;
}

.app-stats {
  display: flex;
  justify-content: center;
  gap: 6px;
  padding: 8px 16px;
  background: #f7f9fc;
  border-bottom: 1px solid #e6ebf2;
  color: #5f6b7a;
  font-size: 12px;
}

.app-nav {
  background: transparent;
  border-bottom: none;
}

.app-nav .el-menu-item {
  color: #dcebff;
}

.app-nav .el-menu-item.is-active {
  color: #fff;
  border-bottom-color: #fff;
}

.app-footer {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #8a94a3;
  height: auto;
  padding: 16px 0 20px;
}

.app-footer .dot {
  color: #c0c8d2;
}

.app-footer .dir {
  cursor: pointer;
}

.app-footer .stopped {
  color: #c0392b;
}
</style>
