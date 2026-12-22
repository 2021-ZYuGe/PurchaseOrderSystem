<template>
  <aside class="app-sidebar" :class="{ collapsed }">
    <div class="sb-head">
      <span class="side-logo" aria-hidden="true"><el-icon><Document /></el-icon></span>
      <div class="brand" :title="brandTitle">采购下单系统</div>
      <button
        type="button"
        class="collapse-btn"
        :title="collapseTitle"
        :aria-label="collapsed ? '展开侧栏' : '收起侧栏'"
        @click="toggleCollapsed"
      >
        <el-icon><Expand v-if="collapsed" /><Fold v-else /></el-icon>
        <span v-if="collapsed && hasPendingDot" class="collapse-dot" />
      </button>
    </div>

    <div v-if="!collapsed" class="side-section">工作台</div>

    <nav class="sb-nav" aria-label="主导航">
      <RouterLink
        v-for="item in navItems"
        :key="item.key"
        :to="item.to"
        class="sb-item"
        :class="{ active: isActive(item.to) }"
        :title="itemTitle(item)"
      >
        <el-icon><component :is="item.icon" /></el-icon>
        <span class="label">{{ item.label }}</span>
        <span v-if="item.key === 'expiry' && expiryBadgeCount > 0" class="nav-badge">
          {{ expiryBadgeCount > 99 ? '99+' : expiryBadgeCount }}
        </span>
        <span v-if="item.key === 'expiry' && expiryBadgeCount > 0" class="nav-dot" />
      </RouterLink>
    </nav>

    <div class="sb-foot">
      <RouterLink to="/data" class="sb-status" :class="statusTone" :title="statusTitle">
        <span class="status-dot" />
        <span v-if="!collapsed" class="status-text">{{ statusText }}</span>
      </RouterLink>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  AlarmClock,
  Collection,
  Document,
  DocumentAdd,
  Download,
  Expand,
  Fold,
  Refresh,
  ShoppingCart,
} from '@element-plus/icons-vue'

import { useSystem } from '../composables/useSystem'

const COLLAPSE_KEY = 'sidebarCollapsed'
const { expiryBadgeCount, pendingInfo, syncing, syncMessage, dataDir, stats } = useSystem()

const route = useRoute()
const collapsed = ref(localStorage.getItem(COLLAPSE_KEY) === '1')

const navItems = [
  { key: 'order', label: '下单', to: '/', icon: ShoppingCart },
  { key: 'contract', label: '主合同（新签/续签）', to: '/contract', icon: DocumentAdd },
  { key: 'expiry', label: '合同到期', to: '/expiry', icon: AlarmClock },
  { key: 'download', label: '合同下载', to: '/download', icon: Download },
  { key: 'overview', label: '数据总览', to: '/overview', icon: Collection },
  { key: 'data', label: '数据更新', to: '/data', icon: Refresh },
]

function isActive(to: string): boolean {
  return to === '/' ? route.path === '/' : route.path.startsWith(to)
}

function toggleCollapsed() {
  collapsed.value = !collapsed.value
  try {
    localStorage.setItem(COLLAPSE_KEY, collapsed.value ? '1' : '0')
  } catch {
    /* 存储不可用不影响使用 */
  }
}

const brandTitle = computed(() => (dataDir.value ? `数据目录：${dataDir.value}` : '采购下单系统'))

const hasPendingDot = computed(
  () => pendingInfo.count > 0 || pendingInfo.unconfigured || pendingInfo.unavailable.length > 0,
)

const collapseTitle = computed(() => {
  const base = collapsed.value ? '展开侧栏' : '收起侧栏'
  if (!collapsed.value) return base
  if (pendingInfo.count > 0) return `${base}（发现 ${pendingInfo.count} 份新合同待导入）`
  if (pendingInfo.unconfigured) return `${base}（未配置合同目录）`
  if (pendingInfo.unavailable.length) return `${base}（合同来源目录不可连接）`
  return base
})

function itemTitle(item: { key: string; label: string }): string | undefined {
  if (!collapsed.value) return undefined
  if (item.key === 'expiry' && expiryBadgeCount.value > 0) {
    return `${item.label}（${expiryBadgeCount.value} 家 30 天内到期）`
  }
  return item.label
}

const statusTone = computed(() => {
  if (syncing.value) return 'info'
  if (pendingInfo.count > 0 || pendingInfo.unconfigured || pendingInfo.unavailable.length > 0) return 'warn'
  return 'muted'
})

const statusText = computed(() => {
  if (syncing.value) return syncMessage.value || '正在更新…'
  if (pendingInfo.count > 0) return `${pendingInfo.count} 份待导入`
  if (pendingInfo.unconfigured) return '未配置合同目录'
  if (pendingInfo.unavailable.length) return '来源目录不可连接'
  return stats.updated ? `数据更新 ${stats.updated}` : '数据状态未知'
})

const statusTitle = computed(() => {
  if (syncing.value) return syncMessage.value || '正在更新合同…'
  if (pendingInfo.count > 0) return `发现 ${pendingInfo.count} 份新合同待导入，点击进入数据更新`
  if (pendingInfo.unconfigured) return '未配置合同目录，点击进入数据更新'
  if (pendingInfo.unavailable.length) {
    return `合同来源目录不可连接：${pendingInfo.unavailable[0] || ''}（点击进入数据更新）`
  }
  return stats.updated ? `数据更新 ${stats.updated}，点击进入数据更新` : '点击进入数据更新'
})
</script>

<style scoped>
.app-sidebar {
  position: sticky;
  top: 0;
  align-self: flex-start;
  display: flex;
  flex-direction: column;
  width: var(--sidebar-w);
  height: 100vh;
  flex-shrink: 0;
  overflow: hidden;
  background: linear-gradient(180deg, #14304b 0%, #122b43 46%, #0f263c 100%);
  color: rgba(226, 232, 240, 0.72);
  transition: width 0.18s ease;
}

.app-sidebar::before {
  content: '';
  position: absolute;
  left: -40px;
  top: -60px;
  width: 220px;
  height: 220px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.22), transparent 68%);
  pointer-events: none;
}

.app-sidebar.collapsed {
  width: var(--sidebar-w-collapsed);
}

.sb-head {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 66px;
  padding: 18px 12px 14px 16px;
}

.side-logo {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 10px;
  background: linear-gradient(140deg, #60a5fa, #2563eb 70%);
  color: #fff;
  font-size: 18px;
  box-shadow: 0 6px 14px -4px rgba(37, 99, 235, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.brand {
  flex: 1;
  min-width: 0;
  font-size: 14.5px;
  font-weight: 600;
  color: #f1f5f9;
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.collapsed .sb-head {
  justify-content: center;
  padding: 18px 0 14px;
}

.collapsed .brand,
.collapsed .side-logo {
  display: none;
}

.collapse-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.06);
  color: #e2e8f0;
  cursor: pointer;
  transition: background-color 0.15s;
}

.collapse-btn:hover {
  background: rgba(255, 255, 255, 0.13);
}

.collapse-dot {
  position: absolute;
  top: -3px;
  right: -3px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #f59e0b;
  border: 1.5px solid #122b43;
}

.side-section {
  position: relative;
  padding: 8px 20px 6px;
  font-size: 11px;
  letter-spacing: 0.1em;
  color: rgba(203, 213, 225, 0.42);
}

.sb-nav {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 0 10px 10px;
  overflow-y: auto;
}

.sb-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 40px;
  padding: 0 12px;
  border-radius: 9px;
  color: rgba(226, 232, 240, 0.72);
  font-size: 13.5px;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.15s, color 0.15s;
}

.sb-item:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #fff;
}

.sb-item.active {
  background: linear-gradient(90deg, rgba(59, 130, 246, 0.3), rgba(59, 130, 246, 0.1));
  color: #fff;
  font-weight: 500;
}

.sb-item.active::before {
  content: '';
  position: absolute;
  left: -10px;
  top: 9px;
  bottom: 9px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: #60a5fa;
}

.sb-item .el-icon {
  font-size: 17px;
  flex-shrink: 0;
}

.sb-item.active .el-icon {
  color: #93c5fd;
}

.sb-item .label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 17px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.2);
  color: #fcd34d;
  font-size: 10.5px;
  font-weight: 600;
}

.nav-dot {
  display: none;
}

.collapsed .sb-nav {
  padding: 4px 6px 10px;
}

.collapsed .sb-item {
  justify-content: center;
  padding: 0;
}

.collapsed .sb-item.active::before {
  left: -6px;
}

.collapsed .sb-item .label,
.collapsed .sb-item .nav-badge {
  display: none;
}

.collapsed .sb-item .nav-dot {
  display: block;
  position: absolute;
  top: 6px;
  right: 8px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.18);
}

.sb-foot {
  position: relative;
  margin: 0 12px 14px;
  padding: 10px 12px;
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.collapsed .sb-foot {
  margin: 0 8px 12px;
  padding: 8px;
  display: flex;
  justify-content: center;
}

.sb-status {
  display: flex;
  align-items: center;
  gap: 8px;
  border-radius: 7px;
  color: rgba(226, 232, 240, 0.78);
  font-size: 11.5px;
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
}

.sb-status:hover {
  color: #fff;
}

.status-dot {
  width: 6px;
  height: 6px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.16);
}

.sb-status.muted .status-text {
  color: rgba(203, 213, 225, 0.6);
}

.sb-status.warn {
  color: #fcd34d;
}

.sb-status.warn .status-dot {
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.18);
}

.sb-status.info .status-dot {
  background: #60a5fa;
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.18);
}

.status-text {
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
