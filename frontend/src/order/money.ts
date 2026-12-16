// 单价按分输入。小数数量先按十进制相乘，每行四舍五入到分后再汇总。
export function lineCents(price: string, qty: string): number | null {
  if (!validPrice(price) || !validQuantity(qty)) return null
  const [yuan, cents = ''] = price.split('.')
  const [units, fraction = ''] = qty.split('.')
  const scale = 10n ** BigInt(fraction.length)
  const product = BigInt(yuan + cents.padEnd(2, '0')) * BigInt(units + fraction)
  return Number((product + scale / 2n) / scale)
}

export function validPrice(value: string) {
  return /^(?:\d+\.?\d{0,2}|\.\d{1,2})$/.test(value) && Number.isFinite(Number(value))
}

export function validQuantity(value: string) {
  return /^(?:\d+\.?\d*|\.\d+)$/.test(value) && Number.isFinite(Number(value)) && Number(value) > 0
}

export function payment(cents: number, mode: 'full' | 'p30' | 'p50') {
  if (!Number.isSafeInteger(cents) || cents < 0 || cents > (Number.MAX_SAFE_INTEGER - 5) / 10) {
    throw new Error('订单金额超出可精确计算的范围，请核对单价和数量')
  }
  const rate = mode === 'p30' ? 3 : mode === 'p50' ? 5 : 10
  const advance = Math.floor((cents * rate + 5) / 10)
  return { total: cents / 100, advance: advance / 100, balance: (cents - advance) / 100 }
}
