// 导出文件统一入口：能弹「另存为」就让你自己选保存位置（Chrome / Edge 的 File System Access API），
// 选不了时退回浏览器默认下载目录，文件不会丢。
// - 取消（AbortError）＝ 没导出，不会偷偷下到默认目录。
// - 写完回读校验文件大小：文件被占用、同步盘占位或磁盘问题可能让落盘文件变空/截断，
//   校验不过按失败处理（退回默认下载并明确提示，不让人拿到空白 Word）。
// - 自动化浏览器（Playwright / Puppeteer，navigator.webdriver）弹不出系统保存框，直接走默认下载，
//   否则 _e2e/main_flow.js 的导出校验拿不到文件。

type PickerType = { description: string; accept: Record<string, string[]> }
type PickerOptions = { suggestedName?: string; types?: PickerType[] }
type WritableLike = { write(data: Blob): Promise<void>; close(): Promise<void> }
type FileHandleLike = { createWritable(): Promise<WritableLike>; getFile(): Promise<{ size: number }> }

declare global {
  interface Window {
    showSaveFilePicker?: (options?: PickerOptions) => Promise<FileHandleLike>
  }
}

export type SaveResult = 'saved' | 'cancelled' | 'downloaded'
// reason 只在「弹了保存窗口但写入失败、已退回默认下载目录」时存在
export type SaveOutcome = { result: SaveResult; reason?: string }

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

function failReason(e: unknown): string {
  const err = (e || {}) as { name?: string; message?: string }
  switch (err.name) {
    case 'NoModificationAllowedError':
    case 'NotReadableError':
    case 'InvalidStateError':
      return '文件可能正被 Word / WPS 打开或被占用'
    case 'QuotaExceededError':
    case 'NoSpaceError':
      return '磁盘空间不足'
    case 'SecurityError':
      return '没有写入该位置的权限'
    case 'NotFoundError':
      return '保存位置已不存在'
    case 'TypeError':
      return '文件名或保存位置不可用'
    case 'VerifyError':
      return err.message || '写入后的文件大小不对'
    default:
      return err.name || err.message || '未知错误'
  }
}

export async function saveBlob(blob: Blob, filename: string): Promise<SaveOutcome> {
  if (!blob || blob.size === 0) throw new Error('导出的文件是空的，已取消保存')
  if (canPickPath()) {
    try {
      const handle = await window.showSaveFilePicker!({ suggestedName: filename, types: DOCX_TYPES })
      const writable = await handle.createWritable()
      await writable.write(blob)
      await writable.close()
      const written = await handle.getFile()
      if (written.size !== blob.size) {
        const e = new Error(`写入后大小 ${written.size} 字节，与预期 ${blob.size} 字节不一致`)
        e.name = 'VerifyError'
        throw e
      }
      return { result: 'saved' }
    } catch (e) {
      if ((e as { name?: string } | null)?.name === 'AbortError') return { result: 'cancelled' }
      // 其它失败（用户激活过期、非安全上下文、写盘失败）→ 退回默认下载，别把文件弄丢，
      // 并把失败原因带给用户，提示里说明刚才选的位置可能留下空文件。
      downloadByAnchor(blob, filename)
      return { result: 'downloaded', reason: failReason(e) }
    }
  }
  downloadByAnchor(blob, filename)
  return { result: 'downloaded' }
}

export async function saveUrl(url: string, filename: string): Promise<SaveOutcome> {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) throw new Error(`下载失败：${res.status} ${url}`)
  return saveBlob(await res.blob(), filename)
}

export function saveText(what: string, saved: SaveOutcome): string {
  if (saved.result === 'saved') return `${what}已保存到你选的位置。`
  if (saved.result === 'cancelled') return `已取消保存，${what}没有导出。`
  if (saved.reason) {
    return `保存到你选的位置失败（${saved.reason}），${what}已改存到浏览器默认下载目录；刚才选的位置可能留下空文件或不完整的文件，请以默认下载目录里的那份为准。`
  }
  return `浏览器没有弹出保存对话框，${what}已下载到默认下载目录。`
}
