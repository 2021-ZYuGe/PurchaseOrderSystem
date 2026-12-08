<template>
  <el-container class="app-shell">
    <el-header class="app-header">
      <div class="brand">采购下单系统 · 新版</div>
      <el-menu mode="horizontal" :ellipsis="false" :default-active="$route.path" router class="app-nav">
        <el-menu-item index="/">下单</el-menu-item>
        <el-menu-item index="/contract">合同</el-menu-item>
      </el-menu>
    </el-header>
    <el-main>
      <router-view />
    </el-main>
    <el-footer class="app-footer">
      <span>v{{ info.version || '—' }}</span>
      <span class="dot">·</span>
      <span class="dir" title="点击复制数据目录" @click="copyDataDir">数据目录：{{ info.data_dir || '—' }}</span>
    </el-footer>
  </el-container>
</template>

<script setup lang="ts">
import { onMounted, reactive } from 'vue'

const info = reactive({ version: '', data_dir: '' })

onMounted(async () => {
  try {
    const r = await fetch('/api/system/info', { cache: 'no-store' })
    const j = await r.json()
    info.version = j.version || ''
    info.data_dir = j.data_dir || ''
  } catch {
    /* 后端未就绪时不显示页脚信息 */
  }
})

async function copyDataDir() {
  try {
    await navigator.clipboard.writeText(info.data_dir)
  } catch {
    /* 剪贴板不可用就忽略 */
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
</style>
