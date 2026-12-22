// 平台相关展示文案（仅影响占位符文字，不影响逻辑）。
export const isMac =
  typeof navigator !== 'undefined' &&
  /Mac/i.test((navigator.platform || '') + ' ' + (navigator.userAgent || ''))

export const CONTRACT_PATH_PLACEHOLDER = isMac
  ? '例如 /Users/你/Desktop/合同下载'
  : '例如 C:\\Users\\...\\合同下载'
