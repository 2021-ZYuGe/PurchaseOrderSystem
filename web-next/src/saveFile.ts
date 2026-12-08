// 导出文件统一入口：能弹「另存为」就让你自己选保存位置（Chrome / Edge 的 File System Access API），
// 选不了时退回浏览器默认下载目录，文件不会丢。
// - 取消（AbortError）＝ 没导出，不会偷偷下到默认目录。
// - 自动化浏览器（Playwright / Puppeteer，navigator.webdriver）弹不出系统保存框，直接走默认下载，
//   否则 _e2e/main_flow.js 的导出校验拿不到文件。

type PickerType = { description: string; accept: Record<string, string[]> }
type PickerOptions = { suggestedName?: string; types?: PickerType[] }
type WritableLike = { write(data: Blob): Promise<void>; close(): Promise<void> }
type FileHandleLike = { createWritable(): Promise<WritableLike> }

declare global {
  interface Window {
    showSaveFilePicker?: (options?: PickerOptions) => Promise<FileHandleLike>
  }
}

export type SaveResult = 'saved' | 'cancelled' | 'downloaded'

const DOCX_TYPES: PickerType[] = [
  {
    description: 'Word 文档',
    accept: {
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
    },
  },
]

function downloadByAnchor(blob: Blob, filename: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 3000)
}

function canPickPath(): boolean {
  return typeof window.showSaveFilePicker === 'function' && !navigator.webdriver
}

export async function saveBlob(blob: Blob, filename: string): Promise<SaveResult> {
  if (canPickPath()) {
    try {
      const handle = await window.showSaveFilePicker!({ suggestedName: filename, types: DOCX_TYPES })
      const writable = await handle.createWritable()
      await writable.write(blob)
      await writable.close()
      return 'saved'
    } catch (e) {
      if ((e as { name?: string } | null)?.name === 'AbortError') return 'cancelled'
      // 其它失败（用户激活过期、非安全上下文、写盘失败）→ 退回默认下载，别把文件弄丢
    }
  }
  downloadByAnchor(blob, filename)
  return 'downloaded'
}

export async function saveUrl(url: string, filename: string): Promise<SaveResult> {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) throw new Error(`下载失败：${res.status} ${url}`)
  return saveBlob(await res.blob(), filename)
}

export function saveText(what: string, result: SaveResult): string {
  if (result === 'saved') return `${what}已保存到你选的位置。`
  if (result === 'cancelled') return `已取消保存，${what}没有导出。`
  return `浏览器没有弹出保存对话框，${what}已下载到默认下载目录。`
}
