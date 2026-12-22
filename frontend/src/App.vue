<template>
  <div class="app-layout">
    <AppSidebar />
    <main class="app-main">
      <div class="app-content">
        <router-view />
      </div>
    </main>
    <OnboardingWizard />
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'

import AppSidebar from './components/AppSidebar.vue'
import OnboardingWizard from './components/OnboardingWizard.vue'
import { installOnboardingAutoPrompt } from './composables/onboarding'
import { loadExpiry, refreshAllStatus, refreshStatus } from './composables/useSystem'

installOnboardingAutoPrompt()

let aliveSource: EventSource | null = null

function onVisible() {
  if (!document.hidden) {
    loadExpiry()
    refreshStatus()
  }
}

onMounted(async () => {
  refreshAllStatus()
  document.addEventListener('visibilitychange', onVisible)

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
        try {
          es.close()
        } catch {
          /* 忽略 */
        }
      }
      window.addEventListener('pagehide', bye)
    }
  } catch {
    /* 心跳失败不影响页面 */
  }
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', onVisible)
  try {
    aliveSource?.close()
  } catch {
    /* 忽略 */
  }
})
</script>

<style>
html,
body,
#app {
  min-height: 100%;
  margin: 0;
}

.app-layout {
  display: flex;
  min-height: 100vh;
}

.app-main {
  flex: 1;
  min-width: 0;
  padding: 22px 28px 64px;
}

.app-content {
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
}
</style>
