<template>
  <aside class="app-sidebar" :class="{ collapsed }">
    <div class="sb-head">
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
  background: var(--brand-deep);
  color: #cbd5e1;
  transition: width 0.18s ease;
}

.app-sidebar.collapsed {
  width: var(--sidebar-w-collapsed);
}

.sb-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 60px;
  padding: 14px 12px 10px 16px;
}

.brand {
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.collapsed .sb-head {
  justify-content: center;
  padding: 14px 0 10px;
}

.collapsed .brand {
  display: none;
}

.collapse-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
  cursor: pointer;
  transition: background-color 0.15s;
}

.collapse-btn:hover {
  background: rgba(255, 255, 255, 0.18);
}

.collapse-dot {
  position: absolute;
  top: -3px;
  right: -3px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--warning);
  border: 1.5px solid var(--brand-deep);
}

.sb-nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px;
  overflow-y: auto;
}

.sb-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  color: #cbd5e1;
  font-size: 13px;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.15s, color 0.15s;
}

.sb-item:hover {
  background: rgba(255, 255, 255, 0.09);
  color: #fff;
}

.sb-item.active {
  background: rgba(255, 255, 255, 0.17);
  color: #fff;
  font-weight: 600;
}

.sb-item .el-icon {
  font-size: 16px;
  flex-shrink: 0;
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
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: var(--danger);
  color: #fff;
  font-size: 11px;
  font-weight: 600;
}

.nav-dot {
  display: none;
}

.collapsed .sb-nav {
  padding: 10px 6px;
}

.collapsed .sb-item {
  justify-content: center;
  padding: 10px 0;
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
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--danger);
}

.sb-foot {
  padding: 10px 12px 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
}

.collapsed .sb-foot {
  padding: 10px 0 14px;
  display: flex;
  justify-content: center;
}

.sb-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 6px;
  color: #cbd5e1;
  font-size: 12px;
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
}

.sb-status:hover {
  background: rgba(255, 255, 255, 0.09);
  color: #fff;
}

.status-dot {
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--success);
}

.sb-status.muted .status-text {
  color: var(--ink-400);
}

.sb-status.warn {
  color: var(--warning);
}

.sb-status.warn .status-dot {
  background: var(--warning);
}

.sb-status.info .status-dot {
  background: var(--brand);
}

.status-text {
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
