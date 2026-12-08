// 下单页《产品订购清单》docx 生成：从旧 web/app.js 的 DocxBuilder 原样移植。
// 不依赖任何库：自己拼 OOXML + 造 zip（store 模式），保证与旧页面导出结果逐字节一致。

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

const esc = (s: unknown): string =>
  String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/\u000B/g, ' ')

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
  total: number
}

export async function buildOrderDoc(input: OrderDocInput): Promise<{ blob: Blob; filename: string }> {
  const { supplierName, partyAName, mainDate, items, deliveryAddr, payMode, total } = input
  let mainDateTxt = '【      】年【     】月【     】日'
  if (mainDate) {
    const p = mainDate.split('-').map(Number)
    mainDateTxt = `【${p[0]}】年【${p[1]}】月【${p[2]}】日`
  }
  let payText = ''
  if (payMode === 'full') {
    payText = `本产品订单总金额为${fmtAmt(total)}元，签订本产品订购清单，并经甲乙双方确认当次甲方应付金额后，甲方应及时向乙方付款。乙方应在甲方支付全部款项后7个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
  } else if (payMode === 'p30') {
    payText = `本产品订单总金额为${fmtAmt(total)}元，甲方签订合同后10个工作日内向乙方支付30%预付款，即${fmtAmt(total * 0.3)}元。乙方在收到预付款后20个自然日内完成生产，乙方生产完成后通知甲方，甲方收到通知后支付剩余尾款${fmtAmt(total * 0.7)}元。乙方应在甲方收货检验合格10个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
  } else {
    payText = `本产品订单总金额为${fmtAmt(total)}元，甲方签订合同后10个工作日内向乙方支付50%预付款，即${fmtAmt(total * 0.5)}元。乙方在收到预付款后20个自然日内完成生产，乙方生产完成后通知甲方，甲方收到通知后支付剩余尾款${fmtAmt(total * 0.5)}元。乙方应在甲方收货检验合格10个工作日内向甲方开具等额合法有效的13%增值税专用发票。`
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
