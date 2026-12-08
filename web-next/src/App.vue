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
  </el-container>
</template>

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
</style>
