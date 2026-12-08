// 供应商下拉只列公司名。
// 数据库里有一批"供应商名"其实是合同/项目标题（导入时拿文件名兜底），例如
// 「兴趣岛x唱歌初阶索爱音响&麦克风6000套&耳机1000套采」「业务合作协议」「联系人：」。
// 它们不是能下单的公司，搜关键词时会混进下拉（docs/已知缺陷.md P5），
// 这里只在展示层挡掉：不改数据库、不改解析器，也不影响到期面板与合同台账。
import type { Supplier } from '../api/client'

// 出现这些字样的"供应商名"都是文件/合同标题，不是公司名。
// 「兴趣岛」是我方甲方主体，出现在乙方名称里同样是文件名兜底留下的脏名。
const DOC_TITLE_MARKERS = [
  '合同',
  '协议',
  '任务书',
  '拍摄',
  '立项',
  '截图',
  '费用',
  '保密',
  '著作权',
  '文化建设',
  '联系人',
  'docx',
  '清洁版',
  '兴趣岛',
]

export function isCompanyName(name: string | undefined | null): boolean {
  const n = String(name || '').trim()
  if (!n) return false
  return !DOC_TITLE_MARKERS.some((m) => n.includes(m))
}

export function companySuppliers(list: Supplier[]): Supplier[] {
  return list.filter((s) => isCompanyName(s.name))
}
