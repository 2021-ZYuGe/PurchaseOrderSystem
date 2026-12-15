<template>
  <div class="data-page">
    <el-card class="block">
      <template #header>数据概况</template>
      <div class="stat-grid">
        <div class="stat-card">
          <div class="stat-label">产品库</div>
          <div class="stat-num">{{ stats.products }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">供应商</div>
          <div class="stat-num">{{ stats.suppliers }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">合同台账</div>
          <div class="stat-num">{{ stats.contracts }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">数据更新</div>
          <div class="stat-num stat-date">{{ stats.updated || '—' }}</div>
        </div>
      </div>
    </el-card>

    <el-card class="block">
      <template #header>合同来源目录</template>
      <div v-if="pendingInfo.unconfigured" class="warn-box">
        <div class="warn-title">未配置合同目录</div>
        <div>{{ pendingInfo.message || '请在 config/本机.json 的 contract_sources 中填写至少一个合同目录，保存后刷新页面。' }}</div>
      </div>
      <template v-else>
        <div class="dir-block">
          <div class="dir-title">已检查目录 <span class="hint">（只读）</span></div>
          <ul v-if="pendingInfo.checkedDirs.length" class="dir-list">
            <li v-for="d in pendingInfo.checkedDirs" :key="d">{{ d }}</li>
          </ul>
          <div v-else class="hint">暂未返回已检查目录（可点击下方「立即更新」前先刷新检查）。</div>
        </div>
        <div v-if="pendingInfo.unavailable.length" class="dir-block">
          <div class="dir-title warn-text">不可用目录</div>
          <ul class="dir-list">
            <li v-for="d in pendingInfo.unavailable" :key="d">{{ d }}</li>
          </ul>
        </div>
        <div class="hint">目录路径由 config/本机.json 的 contract_sources 配置，本页只读展示；页面内修改入口后续版本提供。</div>
      </template>
    </el-card>

    <el-card class="block">
      <template #header>待导入合同</template>
      <template v-if="pendingInfo.unconfigured">
        <div class="hint">合同来源目录未配置，无法检查新合同。</div>
      </template>
      <template v-else>
        <div v-if="pendingInfo.count > 0" class="pending-block">
          <div class="pending-main">
            发现 <b>{{ pendingInfo.count }}</b> 份新合同还没导入<template v-if="pendingInfo.latest">（最新 {{ String(pendingInfo.latest).slice(0, 10) }}）</template>
          </div>
          <div v-if="pendingInfo.sample.length" class="sample-block">
            <div class="dir-title">待导入样例</div>
            <ul class="dir-list">
              <li v-for="s in pendingInfo.sample" :key="s">{{ s }}</li>
            </ul>
          </div>
        </div>
        <div v-else-if="pendingInfo.unavailable.length" class="pending-main warn-text">
          合同来源目录不可连接，无法检查新合同。
        </div>
        <div v-else class="pending-main ok-text">已核对合同来源目录，没有未导入的新合同。</div>

        <div v-if="pendingInfo.checkedAt" class="hint">
          检查时间：{{ pendingInfo.checkedAt }} · 已收录 {{ pendingInfo.imported }} 个文件
        </div>

        <div v-if="syncing || syncMessage" class="sync-progress">
          <el-icon class="is-loading"><Loading /></el-icon>
          <span>{{ syncMessage || '正在更新…' }}</span>
        </div>

        <div class="actions">
          <el-button type="primary" :loading="syncing" :disabled="pendingInfo.count <= 0 || syncing" @click="onSync">
            立即更新
          </el-button>
          <span class="hint">更新会扫描全部合同来源目录、导入全部新合同；完成后页面自动刷新并恢复当前选中的供应商。</span>
        </div>
      </template>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { Loading } from '@element-plus/icons-vue'

import { useSystem } from '../composables/useSystem'

const { stats, pendingInfo, syncing, syncMessage, startSync, refreshAllStatus } = useSystem()

function onSync() {
  startSync()
}

onMounted(() => {
  refreshAllStatus()
})
</script>

<style scoped>
.data-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}

.stat-card {
  background: var(--surface-sunken);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px 14px;
}

.stat-label {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.stat-num {
  font-size: 22px;
  font-weight: 600;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

.stat-date {
  font-size: 18px;
}

.hint {
  font-size: 12px;
  color: var(--text-subtle);
  line-height: 1.7;
}

.warn-text {
  color: var(--warning);
}

.ok-text {
  color: var(--success);
}

.dir-block {
  margin-bottom: 10px;
}

.dir-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.dir-list {
  margin: 0;
  padding-left: 18px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.8;
  word-break: break-all;
}

.warn-box {
  background: #fff8e1;
  border: 1px solid #f0d58c;
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  color: #7a5a12;
  font-size: 13px;
  line-height: 1.7;
}

.warn-title {
  font-weight: 600;
  margin-bottom: 2px;
}

.pending-block {
  margin-bottom: 8px;
}

.pending-main {
  font-size: 13px;
  line-height: 1.8;
}

.sample-block {
  margin-top: 8px;
}

.sync-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 0;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--brand-tint);
  color: var(--brand-strong);
  font-size: 13px;
}

.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 12px;
}
</style>
