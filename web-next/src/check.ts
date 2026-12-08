// 类型契约检查：字段改名后这里必须编译失败。
import type { components } from './types/api'

type Product = components['schemas']['Product']

export function productName(p: Product): string {
  return p.name
}
