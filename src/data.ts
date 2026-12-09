import selection from '../config/brand-radar-selected.json'
import sources from '../config/sources.json'

export const { brands, categories } = selection
export { sources }
export type Brand = (typeof brands)[number]
export const brandsById = new Map(brands.map(brand => [brand.id, brand]))
export const types = [
  { id: 'collab', label: '联名合作' },
  { id: 'launch', label: '新品发售' },
  { id: 'limited', label: '限定周边' },
  { id: 'event', label: '线下活动' },
] as const
export type Category = (typeof types)[number]['id']
export const typeLabel = (id: Category) => types.find(type => type.id === id)?.label ?? id

export interface Article {
  id: string
  brandId: string
  brandIds?: string[]
  sourceId: string
  sourceName: string
  sourceKind?: 'official' | 'media'
  title: string
  category: Category
  url: string
  publishedAt: string | null
  firstSeenAt: string
  eventDate: string | null
  city?: '上海' | '北京'
  imageUrl?: string
  imageAlt?: string
}
export const articleBrands = (article: Article) => article.brandIds ?? [article.brandId]
export const sourceLabel = (article: Article) => article.sourceKind === 'media' ? '媒体报道' : '官方公告'

export interface Snapshot {
  schemaVersion: 1
  lastSuccessfulCheckAt: string | null
  articles: Article[]
  checks: Record<string, { status: 'success' | 'error'; checkedAt: string; lastSuccessAt?: string; error?: string }>
}

export function dateLabel(date?: string | null, empty = '未知', time = false) {
  if (!date || !Number.isFinite(Date.parse(date))) return empty
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
    ...(time ? { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' } : {}),
  }).format(new Date(date))
}

export function httpsLink(value: string) {
  try { return new URL(value).protocol === 'https:' ? value : undefined } catch { return undefined }
}

export function isSnapshot(value: unknown): value is Snapshot {
  if (!value || typeof value !== 'object') return false
  const data = value as Snapshot
  const validDate = (date: unknown) => typeof date === 'string' && Number.isFinite(Date.parse(date))
  const nullableDate = (date: unknown) => date === null || validDate(date)
  return data.schemaVersion === 1 && nullableDate(data.lastSuccessfulCheckAt) && !!data.checks
    && typeof data.checks === 'object' && !Array.isArray(data.checks)
    && Array.isArray(data.articles) && data.articles.every(item => item
      && typeof item.id === 'string' && typeof item.brandId === 'string'
      && (item.brandIds === undefined || (Array.isArray(item.brandIds) && item.brandIds.length > 0 && item.brandIds.every(id => typeof id === 'string')))
      && (item.sourceKind === undefined || item.sourceKind === 'official' || item.sourceKind === 'media')
      && (item.imageUrl === undefined || (typeof item.imageUrl === 'string' && httpsLink(item.imageUrl)))
      && typeof item.sourceId === 'string' && typeof item.sourceName === 'string'
      && typeof item.title === 'string' && typeof item.url === 'string' && httpsLink(item.url)
      && types.some(type => type.id === item.category)
      && nullableDate(item.publishedAt) && validDate(item.firstSeenAt)
      && (item.eventDate === null || (validDate(item.eventDate) && /^\d{4}-\d{2}-\d{2}$/.test(item.eventDate))))
}
