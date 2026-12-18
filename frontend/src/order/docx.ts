// 下单页《产品订购清单》docx 生成：从旧 web/app.js 的 DocxBuilder 原样移植。
// 不依赖任何库：自己拼 OOXML + 造 zip（store 模式），保证与旧页面导出结果逐字节一致。

import { lineCents, payment } from './money'

type Para = {
  t: string
  size?: number
  color?: string
  align?: string
  bold?: boolean
  spaceBefore?: number
  spaceAfter?: number
  line?: number
}

type Cell = {
  text?: string
  image?: string
  ext?: string
  wtwips?: number
  htwips?: number
  align?: string
  bold?: boolean
  shade?: string
  gridSpan?: number
  color?: string
}

type Media = { b64: string; ext: string }

// XML 1.0 只允许 \t \n \r 与 >= 0x20 的字符。页面输入（尤其甲方地址）若带进别的
// 控制字符（如 \x01、\x0C），生成的 document.xml 不合法，Word/WPS 会报错或显示空白。
// 这些字符统一替换成空格（原来只处理了 \x0B）。
const esc = (s: unknown): string =>
  String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g, ' ')

const CRC_TABLE = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    t[n] = c >>> 0
  }
  return t
})()

function crc32(u8: Uint8Array): number {
  let c = 0xffffffff
  for (let i = 0; i < u8.length; i++) c = CRC_TABLE[(c ^ u8[i]) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}

const TE = new TextEncoder()
const u16 = (n: number) => [n & 0xff, (n >>> 8) & 0xff]
const u32 = (n: number) => [n & 0xff, (n >>> 8) & 0xff, (n >>> 16) & 0xff, (n >>> 24) & 0xff]
const cat = (arrs: Uint8Array[]): Uint8Array => {
  let len = 0
  arrs.forEach((a) => (len += a.length))
  const out = new Uint8Array(len)
  let p = 0
  arrs.forEach((a) => {
    out.set(a, p)
    p += a.length
  })
  return out
}

function zipStore(files: { name: string; data: Uint8Array }[]): Blob {
  const locals: Uint8Array[] = []
  const centrals: Uint8Array[] = []
  let off = 0
  files.forEach((f) => {
    const data = f.data
    const name = TE.encode(f.name)
    const crc = crc32(data)
    const lh = cat([
      Uint8Array.from(u32(0x04034b50)), Uint8Array.from(u16(20)), Uint8Array.from(u16(0x0800)),
      Uint8Array.from(u16(0)), Uint8Array.from(u16(0)), Uint8Array.from(u16(0)),
      Uint8Array.from(u32(crc)), Uint8Array.from(u32(data.length)), Uint8Array.from(u32(data.length)),
      Uint8Array.from(u16(name.length)), Uint8Array.from(u16(0)),
    ])
    locals.push(lh, name, data)
    centrals.push(
      cat([
        Uint8Array.from(u32(0x02014b50)), Uint8Array.from(u16(20)), Uint8Array.from(u16(20)),
        Uint8Array.from(u16(0x0800)), Uint8Array.from(u16(0)), Uint8Array.from(u16(0)),
        Uint8Array.from(u16(0)), Uint8Array.from(u32(crc)), Uint8Array.from(u32(data.length)),
        Uint8Array.from(u32(data.length)), Uint8Array.from(u16(name.length)), Uint8Array.from(u16(0)),
        Uint8Array.from(u16(0)), Uint8Array.from(u16(0)), Uint8Array.from(u16(0)),
        Uint8Array.from(u32(0)), Uint8Array.from(u32(off)),
      ]),
      name,
    )
    off += lh.length + name.length + data.length
  })
  const cd = cat(centrals)
  const eocd = cat([
    Uint8Array.from(u32(0x06054b50)), Uint8Array.from(u16(0)), Uint8Array.from(u16(0)),
    Uint8Array.from(u16(files.length)), Uint8Array.from(u16(files.length)),
    Uint8Array.from(u32(cd.length)), Uint8Array.from(u32(off)), Uint8Array.from(u16(0)),
  ])
  const toPart = (u: Uint8Array): ArrayBuffer => u.slice().buffer as ArrayBuffer
  return new Blob([toPart(cat(locals)), toPart(cd), toPart(eocd)], {
    type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  })
}

class DocxBuilder {
  paras: Para[] = []
  paras2: Para[] = []
  table: { widths: number[]; rows: Cell[][] } | null = null
  media: Media[] = []

  private _p(p: Para): string {
    const sz = p.size || 21
    const color = p.color ? `<w:color w:val="${p.color}"/>` : ''
    const jc = p.align ? `<w:jc w:val="${p.align}"/>` : ''
    const sp = `<w:spacing w:before="${p.spaceBefore || 40}" w:after="${p.spaceAfter || 80}" w:line="${p.line || 360}" w:lineRule="auto"/>`
    return `<w:p><w:pPr>${sp}${jc}` +
      `<w:rPr><w:rFonts w:ascii="微软雅黑" w:eastAsia="微软雅黑" w:hAnsi="微软雅黑"/>` +
      `<w:b w:val="${p.bold ? 1 : 0}"/><w:sz w:val="${sz}"/><w:szCs w:val="${sz}"/>${color}</w:rPr>` +
      `</w:pPr><w:r><w:rPr><w:rFonts w:ascii="微软雅黑" w:eastAsia="微软雅黑" w:hAnsi="微软雅黑"/>` +
      `<w:b w:val="${p.bold ? 1 : 0}"/><w:sz w:val="${sz}"/><w:szCs w:val="${sz}"/>${color}</w:rPr>` +
      `<w:t xml:space="preserve">${esc(p.t)}</w:t></w:r></w:p>`
  }

  private _cell(c: Cell, w: number, alignFallback?: string): string {
    const align = c.align || alignFallback || 'left'
    let body = ''
    if (c.image) {
      const idx = this.media.length
      this.media.push({ b64: c.image, ext: c.ext || 'png' })
      const cx = (c.wtwips || 1100) * 635
      const cy = (c.htwips || 1100) * 635
      body = `<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="20" w:after="20"/></w:pPr><w:r><w:drawing>` +
        `<wp:inline distT="0" distB="0" distL="0" distR="0">` +
        `<wp:extent cx="${cx}" cy="${cy}"/><wp:docPr id="${idx + 1}" name="img${idx}"/>` +
        `<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">` +
        `<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">` +
        `<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">` +
        `<pic:nvPicPr><pic:cNvPr id="${idx}" name="img${idx}"/><pic:cNvPicPr/></pic:nvPicPr>` +
        `<pic:blipFill><a:blip r:embed="rIdImg${idx}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>` +
        `<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${cx}" cy="${cy}"/></a:xfrm>` +
        `<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>` +
        `</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>`
    } else {
      const sz = c.bold ? 20 : 19
      body = `<w:p><w:pPr><w:jc w:val="${align}"/><w:spacing w:before="30" w:after="30" w:line="260" w:lineRule="auto"/>` +
        `<w:rPr><w:rFonts w:ascii="微软雅黑" w:eastAsia="微软雅黑" w:hAnsi="微软雅黑"/><w:b w:val="${c.bold ? 1 : 0}"/><w:sz w:val="${sz}"/></w:rPr></w:pPr>` +
        `<w:r><w:rPr><w:rFonts w:ascii="微软雅黑" w:eastAsia="微软雅黑" w:hAnsi="微软雅黑"/><w:b w:val="${c.bold ? 1 : 0}"/><w:sz w:val="${sz}"/>` +
        (c.color ? `<w:color w:val="${c.color}"/>` : '') + `</w:rPr>` +
        `<w:t xml:space="preserve">${esc(c.text)}</w:t></w:r></w:p>`
    }
    const shd = c.shade ? `<w:shd w:val="clear" w:color="auto" w:fill="${c.shade}"/>` : ''
    const gs = c.gridSpan ? `<w:gridSpan w:val="${c.gridSpan}"/>` : ''
    return `<w:tc><w:tcPr><w:tcW w:w="${w}" w:type="dxa"/>${gs}${shd}` +
      `<w:vAlign w:val="center"/></w:tcPr>${body}</w:tc>`
  }

  build(): Blob {
    const W = 9040
    let grid = ''
    let tbl = ''
    if (this.table) {
      grid = this.table.widths.map((w) => `<w:gridCol w:w="${w}"/>`).join('')
      tbl = this.table.rows
        .map((r, ri) =>
          `<w:tr><w:trPr><w:trHeight w:val="1000" w:hRule="atLeast"/><w:jc w:val="center"/></w:trPr>` +
          r.map((c, ci) => this._cell(c, this.table!.widths[ci] || 1000, ri === 0 ? 'center' : 'left')).join('') +
          '</w:tr>')
        .join('')
    }
    const borders = '<w:tblBorders>' +
      ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']
        .map((s) => `<w:${s} w:val="single" w:sz="6" w:space="0" w:color="000000"/>`)
        .join('') + '</w:tblBorders>'

    const documentXml =
`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
<w:body>
${this.paras.map((p) => this._p(p)).join('')}
${this.table ? `<w:tbl><w:tblPr><w:tblW w:w="${W}" w:type="dxa"/><w:tblLayout w:type="fixed"/>${borders}<w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>${grid}</w:tblGrid>${tbl}</w:tbl>` : ''}
${this.paras2.map((p) => this._p(p)).join('')}
<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1247" w:right="1300" w:bottom="1247" w:left="1300" w:header="851" w:footer="992" w:gutter="0"/></w:sectPr>
</w:body></w:document>`

    const contentTypes =
`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Default Extension="jpeg" ContentType="image/jpeg"/>
<Default Extension="jpg" ContentType="image/jpeg"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>`

    const rootRels =
`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>`

    const docRels =
`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
${this.media.map((m, i) => `<Relationship Id="rIdImg${i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/img${i}.${m.ext}"/>`).join('')}
</Relationships>`

    const files = [
      { name: '[Content_Types].xml', data: TE.encode(contentTypes) },
      { name: '_rels/.rels', data: TE.encode(rootRels) },
      { name: 'word/document.xml', data: TE.encode(documentXml) },
      { name: 'word/_rels/document.xml.rels', data: TE.encode(docRels) },
    ]
    this.media.forEach((m, i) => {
      const bin = atob(m.b64)
      const u8 = new Uint8Array(bin.length)
      for (let k = 0; k < bin.length; k++) u8[k] = bin.charCodeAt(k)
      files.push({ name: `word/media/img${i}.${m.ext}`, data: u8 })
    })
    return zipStore(files)
  }
}

const imgCache = new Map<string, Promise<string | null>>()

export function loadImgB64(file: string): Promise<string | null> {
  if (imgCache.has(file)) return imgCache.get(file)!
  const p = fetch(`/图片/${encodeURIComponent(file)}`)
    .then(async (r) => {
      if (!r.ok) return null
      const b = new Uint8Array(await r.arrayBuffer())
      let s = ''
      const CH = 0x8000
      for (let i = 0; i < b.length; i += CH) s += String.fromCharCode(...b.subarray(i, i + CH))
      return btoa(s)
    })
    .catch(() => null)
  imgCache.set(file, p)
  return p
}

export function imgSize(b64: string): { w: number; h: number; ext: string } {
  try {
    const bin = atob(b64)
    const u8 = (i: number) => bin.charCodeAt(i)
    if (bin.charCodeAt(0) === 0x89 && bin.charCodeAt(1) === 0x50) {
      return {
        w: (u8(16) << 24) | (u8(17) << 16) | (u8(18) << 8) | u8(19),
        h: (u8(20) << 24) | (u8(21) << 16) | (u8(22) << 8) | u8(23),
        ext: 'png',
      }
    }
    if (bin.charCodeAt(0) === 0xff && bin.charCodeAt(1) === 0xd8) {
      let i = 2
      while (i < bin.length - 9) {
        if (u8(i) !== 0xff) {
          i++
          continue
        }
        const m = u8(i + 1)
        const len = (u8(i + 2) << 8) | u8(i + 3)
        if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) {
          return { h: (u8(i + 5) << 8) | u8(i + 6), w: (u8(i + 7) << 8) | u8(i + 8), ext: 'jpeg' }
        }
        i += 2 + len
      }
    }
  } catch {
    /* 读不出尺寸就用默认值 */
  }
  return { w: 300, h: 300, ext: 'png' }
}

export const ORDER_DELIVERY_YEAR = 2027
export const DELIVERY_ADDR_DEFAULT =
  '广州市花都区花都沿江大道24号永日电梯（昊运仓储公司）张生 17675625750'
export const DEFAULT_REMARK = '以上价格含13%专票+运费'

export const fmtAmt = (n: number): string => {
  const v = Math.round((Number(n) || 0) * 100) / 100
  return v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

export const fmt0 = (n: number): string =>
  Number(n).toLocaleString('zh-CN', { maximumFractionDigits: 0 })

export type OrderItemForDoc = {
  name: string
  spec: string
  qty: string
  price: string
  remark: string
  image: string
  amount: number
}

export type OrderDocInput = {
  supplierName: string
  partyAName: string
  mainDate: string
  items: OrderItemForDoc[]
  deliveryAddr: string
  payMode: 'full' | 'p30' | 'p50'
  totalCents: number
}

export async function buildOrderDoc(input: OrderDocInput): Promise<{ blob: Blob; filename: string }> {
  const { supplierName, partyAName, mainDate, items, deliveryAddr, payMode, totalCents } = input
  const { total, advance, balance } = payment(totalCents, payMode)
  let sum = 0
  for (const item of items) {
    const cents = lineCents(item.price, item.qty)
    if (cents == null || item.amount !== cents / 100) throw new Error('请核对产品单价、数量与金额')
    sum += cents
  }
  if (sum !== totalCents) throw new Error('产品明细与付款总金额不一致')
  let mainDateTxt = '【      】年【     】月【     】日'
  if (mainDate) {
    const p = mainDate.split('-').map(Number)
    mainDateTxt = `【${p[0]}】年【${p[1]}】月【${p[2]}】日`
  }
  let payText = ''
  if (payMode === 'full') {
    payText = `本产品订单总金额为${fmtAmt(total)}元，签订本产品订购清单，并经甲乙双方确认当次甲方应付金额后，甲方应及时向乙方付款。乙方应在甲方支付全部款项后7个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
  } else if (payMode === 'p30') {
    payText = `本产品订单总金额为${fmtAmt(total)}元，甲方签订合同后10个工作日内向乙方支付30%预付款，即${fmtAmt(advance)}元。乙方在收到预付款后20个自然日内完成生产，乙方生产完成后通知甲方，甲方收到通知后支付剩余尾款${fmtAmt(balance)}元。乙方应在甲方收货检验合格10个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
  } else {
    payText = `本产品订单总金额为${fmtAmt(total)}元，甲方签订合同后10个工作日内向乙方支付50%预付款，即${fmtAmt(advance)}元。乙方在收到预付款后20个自然日内完成生产，乙方生产完成后通知甲方，甲方收到通知后支付剩余尾款${fmtAmt(balance)}元。乙方应在甲方收货检验合格10个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
  }
  const today = new Date()
  const dstr = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日`

  const b64List = await Promise.all(items.map((it) => (it.image ? loadImgB64(it.image) : Promise.resolve(null))))
  const doc = new DocxBuilder()
  doc.paras.push({ t: '产品订购清单', align: 'center', bold: true, size: 32, spaceAfter: 240 })
  ;[
    `购货单位（甲方）：${partyAName}`,
    `供货单位（乙方）：${supplierName}`,
    `交货地址：${deliveryAddr}`,
  ].forEach((s) => doc.paras.push({ t: s, size: 21, line: 340 }))
  doc.paras.push({
    t: `甲乙双方已于${mainDateTxt}签订了《购销框架合同》（以下简称“主合同”），现双方协商一致特签订本《产品订购清单》，乙方按以下表格内容及要求及时提供产品：`,
    size: 21,
    line: 340,
    spaceAfter: 160,
  })

  const GREEN = 'D9EAD3'
  const widths = [1700, 1300, 1500, 900, 1000, 1300, 1340]
  const heads = ['商品名称', '商品图片', '规格', '数量（个）', '单个价格', '总金额', '备注']
  doc.table = { widths, rows: [] }
  doc.table.rows.push(heads.map((h) => ({ text: h, align: 'center', bold: true, shade: GREEN })))

  items.forEach((it, i) => {
    const b64 = b64List[i]
    let imgCell: Cell
    if (b64) {
      const sz = imgSize(b64)
      let wT = Math.min(1100, sz.w * 15)
      let hT = Math.round((wT * sz.h) / sz.w)
      if (hT > 1100) {
        hT = 1100
        wT = Math.round((hT * sz.w) / sz.h)
      }
      imgCell = { image: b64, ext: sz.ext, wtwips: wT, htwips: hT }
    } else {
      imgCell = { text: '', align: 'center' }
    }
    doc.table!.rows.push([
      { text: it.name, shade: GREEN },
      imgCell,
      { text: it.spec || '', shade: GREEN },
      { text: it.qty || '', align: 'right', shade: GREEN },
      { text: `${fmtAmt(parseFloat(it.price) || 0)} 元`, align: 'right', shade: GREEN },
      { text: `${fmtAmt(it.amount)} 元`, align: 'right', shade: GREEN },
      { text: (it.remark || '').trim(), shade: GREEN },
    ])
  })
  doc.table.rows.push([
    { text: '合计（含税）', align: 'center', bold: true, gridSpan: 4, shade: GREEN },
    {
      text: `¥${fmtAmt(total)} 元，除前述费用外，甲方无需支付其他费用，乙方应按甲方的要求提供货物。`,
      bold: true,
      gridSpan: 3,
      shade: GREEN,
    },
  ])

  const after: Para[] = [
    { t: '1. 结算方式：' },
    { t: payText },
    { t: `2. 交货时间：乙方应在【${ORDER_DELIVERY_YEAR}】年【　】月【　】日前向甲方提供上述产品。` },
    { t: '3. 本《产品订购清单》作为双方已签订的主合同的一部分，与主合同约定不一致的，以本清单约定为准；本清单内未约定的事宜以双方签订的主合同为准。' },
    { t: '4. 本《产品订购清单》自双方盖章之日起生效，一式贰份，双方各执壹份，具有同等法律效力。' },
    { t: '（此行以下无正文）', size: 18, color: '666666', spaceAfter: 280 },
    { t: `甲方：${partyAName}　　　　乙方：${supplierName}`, spaceBefore: 200, spaceAfter: 240 },
    { t: '（盖章）　　　　　　　　　　　　　　　　（盖章）', spaceAfter: 240 },
    { t: `签署日期：${dstr}　　　　　　　　　　签署日期：${dstr}` },
  ]
  after.forEach((p) => doc.paras2.push(Object.assign({ size: 21, line: 360 }, p)))

  const blob = doc.build()
  const tag = mainDate ? `_主合同${mainDate.replace(/-/g, '')}` : ''
  const filename = `产品订购清单_${supplierName}_${dstr.replace(/\D/g, '')}${tag}.docx`
  return { blob, filename }
}

export type MainContractInput = {
  partyAName: string
  partyAAddr: string
  supplierName: string
  supplierTel: string
  payThreshold: number
}

// 《购销框架合同》主体（首次合作 / 需重签用），从旧 app.js 的 exportMainContract 原样移植
export function buildMainContractDoc(input: MainContractInput): { blob: Blob; filename: string } {
  const { partyAName, partyAAddr, supplierName, supplierTel, payThreshold } = input
  const today = new Date()
  const dstr = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日`
  const endDate = new Date(today.getFullYear() + 1, today.getMonth(), today.getDate())
  endDate.setDate(endDate.getDate() - 1)
  const endYear = endDate.getFullYear()
  const endMonth = endDate.getMonth() + 1
  const endDay = endDate.getDate()

  const doc = new DocxBuilder()
  const P = (t: string, o: Partial<Para> = {}) =>
    doc.paras.push(Object.assign({ t, size: 21, line: 340 }, o))

  P('购销框架合同', { align: 'center', bold: true, size: 32, spaceAfter: 240, line: 300 })
  P('甲方（购货方）：' + partyAName)
  if (partyAAddr) P('甲方地址：' + partyAAddr)
  P('乙方（供货方）：' + supplierName)
  P('根据《中华人民共和国民法典》及其有关法律法规，为明确甲乙双方的权利义务，甲、乙双方经友好协商，就乙方在合作期内为甲方供应产品，达成如下框架合同：', { spaceAfter: 200 })

  P('一、产品的供应', { bold: true })
  P('1、乙方向甲方供应产品的品种、数量、交货日期、交货地点及价格以附件的《产品订购清单》为准。甲方如有新的需求，可在本合同有效期限内与乙方继续签订《产品订购清单》。')
  P('2、乙方接到甲方的购买需求时，应另行准备一定的数量作为备用量，以便及时退换。', { spaceAfter: 160 })

  P('二、产品的质量与保证', { bold: true })
  P('1、乙方向甲方供应的产品的质量应当符合该产品的国家标准和行业标准，没有国家标准和行业标准的按照通常标准或符合合同目的的特定标准。')
  P('2、在乙方每次向甲方供应产品时，双方可在《产品订购清单》上对该产品的具体质量标准进行约定。乙方在向甲方交付产品的同时应当提交所供应产品合格证或质量保证书。')
  P('3、乙方应对其供应的产品质量负责，承担因其产品存在质量问题所引起的全部责任，并赔偿因此给甲方造成的全部损失。乙方保证产品质量保证期为【1】年，自甲方收到货物时起算。', { spaceAfter: 160 })

  P('三、供应产品的具体内容', { bold: true })
  P('供货方式采用乙方一次性发货，除非甲方要求乙方分开发货，发货的运费全部均由乙方承担，若甲方有特殊要求的，则由甲乙双方协商解决。', { spaceAfter: 160 })

  P('四、验收及标准', { bold: true })
  P('1、对于乙方供应的产品，甲方在验收时采用本合同第二条的约定及国家相关法律法规规定作为验收标准及退换货依据。')
  P('2、甲方在验收时，如发现产品不符合验收标准的，有权拒收不合格产品或要求乙方退换，乙方需在甲方要求后【3】日内如数补足或重新交付产品并经验收合格。', { spaceAfter: 160 })

  P('五、供应产品的退换货', { bold: true })
  P('1、乙方在任何时候须保证无条件退换不符合本合同约定及/或甲方要求的产品或者存在质量问题的产品。')
  P('2、因乙方产品质量问题或非甲方原因导致的退换货，产生的全部运费及其他相关费用均由乙方负责。', { spaceAfter: 160 })

  P('六、结算方式', { bold: true })
  P(`1、甲方以银行转账的方式向乙方支付相应款项，具体的结算方式以双方另行签订的《产品订购清单》约定为准。订单总金额低于人民币${fmt0(payThreshold)}元的适用全额付款；达到${fmt0(payThreshold)}元及以上的，可选择30%或50%预付款方式。`)
  P('2、乙方保证向甲方提供的发票为合法有效的。乙方应在收到货款后【15】个工作日内向甲方开具等额合法有效的税率为【13%】的增值税专用发票。')
  P('3、乙方收款账户信息：')
  P('开户名称：' + supplierName)
  P('账　　号：＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿')
  P('开户行：＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', { spaceAfter: 160 })

  P('七、双方权利义务', { bold: true })
  P('1、乙方应当保证其为所供应产品的品牌方，有权授权甲方在线上或线下售卖或赠送本协议项下的产品，保证其所供应的产品及推广素材符合国家相关法律法规的要求，不存在任何知识产权的瑕疵。')
  P('2、双方在合作过程中获知的对方的商业秘密、订购信息等保密信息，在任何时候均不得向第三方披露或公开。', { spaceAfter: 160 })

  P('八、违约责任', { bold: true })
  P('1、任何一方没有充分、及时履行义务的，应当承担违约责任，赔偿给对方造成的全部损失。')
  P('2、乙方逾期发货的，每逾期一天按逾期发货产品总价的1%计算违约金。乙方逾期超过7天的，甲方有权取消本订单。')
  P('3、乙方不得向甲方员工、顾问等相关团队人员提供任何形式的不正当利益（款项或实物金额超过200元），否则甲方有权单方解除本协议且不承担任何违约责任。', { spaceAfter: 160 })

  P('九、争议及诉讼管辖', { bold: true })
  P('甲乙双方因履行本合同发生争议的，应友好协商解决；协商不成的，双方同意由甲方所在地人民法院管辖。', { spaceAfter: 160 })

  P('十、其他', { bold: true })
  P(`1、本合同期限为【壹】年，自【${today.getFullYear()}】年【${today.getMonth() + 1}】月【${today.getDate()}】日起至【${endYear}】年【${endMonth}】月【${endDay}】日止。`)
  P('2、本合同自双方盖章之日起生效，一式贰份，甲乙双方各执壹份，具有同等法律效力。')
  P('3、本合同附件《产品订购清单》作为本合同的一部分，与本合同具有同等法律效力。', { spaceAfter: 320 })

  P(`甲方（盖章）：${partyAName}　　　　乙方（盖章）：${supplierName}`)
  P('法定代表人（签字/盖章）：　　　　　　　　　　　法定代表人（签字/盖章）：')
  P(`乙方联系电话：${supplierTel}`)
  P(`签署日期：${dstr}　　　　　　　　　　签署日期：${dstr}`, { spaceBefore: 160 })

  const blob = doc.build()
  const filename = `购销框架合同_${supplierName}_${dstr.replace(/\D/g, '')}.docx`
  return { blob, filename }
}
