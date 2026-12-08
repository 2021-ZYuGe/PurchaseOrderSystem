// 两家签约主体（甲方）与默认联系信息。改公司名/信用代码/默认地址只改这里。
export const PARTY_A_DEFAULT = '广州兴趣岛信息科技有限公司'

export const PARTY_A_LIST = [
  {
    name: '广州兴趣岛信息科技有限公司',
    code: '91440104MA59C33C5N',
    addr: '广州市天河区奥体南路9号兴创楼二楼203供应链组',
  },
  {
    name: '广州普惠优品电子商贸有限公司',
    code: '91440106MA7LKA4517',
    addr: '广州市天河区奥体南路9号兴创楼二楼203供应链组',
  },
]

export const PARTY_A_CODES: Record<string, string> = Object.fromEntries(
  PARTY_A_LIST.map((p) => [p.name, p.code]),
)
export const PARTY_A_ADDRS: Record<string, string> = Object.fromEntries(
  PARTY_A_LIST.map((p) => [p.name, p.addr || '']),
)

export const PARTY_A_INFO_DEFAULT = {
  contact: '简丽冰',
  tel: '15814464431',
  email: '457263395@qq.com',
}

export const ORDER_PARTY_KEY = 'orderPartyA'
export const ORDER_PARTY_INFO_KEY = 'orderPartyAInfo'
export const ORDER_PARTY_ADDR_KEY = 'orderPartyAAddrs'
export const PARTY_A_FIELDS = ['contact', 'tel', 'email', 'addr'] as const
export type PartyAField = (typeof PARTY_A_FIELDS)[number]
export type PartyAInfo = Record<PartyAField, string>

type InfoStore = Record<string, Partial<PartyAInfo>>

export function partyAInfoStore(): InfoStore {
  try {
    const o = JSON.parse(localStorage.getItem(ORDER_PARTY_INFO_KEY) || '{}')
    return o && typeof o === 'object' ? o : {}
  } catch {
    return {}
  }
}

function defaultPartyAInfo(name: string): PartyAInfo {
  const info: PartyAInfo = {
    ...PARTY_A_INFO_DEFAULT,
    addr: PARTY_A_ADDRS[name] || '',
  }
  try {
    const saved = JSON.parse(localStorage.getItem('partyA_v2') || '{}')
    if (saved && saved.name === name) {
      PARTY_A_FIELDS.forEach((k) => {
        const v = String(saved[k] || '').trim()
        if (v) info[k] = v
      })
    }
  } catch {
    /* 旧数据坏了就忽略 */
  }
  try {
    const legacy = JSON.parse(localStorage.getItem(ORDER_PARTY_ADDR_KEY) || '{}')
    if (legacy[name]) info.addr = legacy[name]
  } catch {
    /* 旧数据坏了就忽略 */
  }
  return info
}

export function partyAInfoOf(name: string): PartyAInfo {
  const mine = partyAInfoStore()[name]
  return mine ? { ...defaultPartyAInfo(name), ...mine } : defaultPartyAInfo(name)
}

export function savePartyAInfo(name: string, info: PartyAInfo): void {
  const store = partyAInfoStore()
  store[name] = info
  localStorage.setItem(ORDER_PARTY_INFO_KEY, JSON.stringify(store))
}
