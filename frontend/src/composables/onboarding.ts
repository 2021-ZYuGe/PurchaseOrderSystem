// 首次配置向导的显示状态与自动弹出规则。
// 触发：页面加载/刷新后，合同来源目录未配置，或已配置但全部目录不可用；
// 点「稍后再说」后本次页面会话不再自动弹，刷新/重开页面或手动入口可再次打开。
import { ref, watch } from 'vue'

import { needsOnboarding, countsLoaded, statusLoaded } from './useSystem'

export const onboardingVisible = ref(false)

let skippedThisSession = false
let installed = false

export function installOnboardingAutoPrompt(): void {
  if (installed) return
  installed = true
  watch(
    [statusLoaded, countsLoaded, needsOnboarding],
    ([loaded, counts, need]) => {
      if (loaded && counts && need && !skippedThisSession) onboardingVisible.value = true
    },
    { immediate: true },
  )
}

export function openOnboarding(): void {
  onboardingVisible.value = true
}

export function skipOnboarding(): void {
  skippedThisSession = true
  onboardingVisible.value = false
}

export function closeOnboarding(): void {
  onboardingVisible.value = false
}
