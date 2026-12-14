import selection from '../config/brand-radar-selected.json'
import sourceConfig from '../config/sources.json'
import partners from '../config/partner-brands.json'

export const brands = [...selection.brands, ...partners]
export const categories = selection.categories
interface FeedSource {
  id: string; name: string; kind?: 'official' | 'media'; brandId?: string
  url: string; siteUrl?: string; status: string; note: string
}
export const sources = sourceConfig as FeedSource[]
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
  mergedIds?: string[]
  sourceId: string
  sourceName: string
  sourceKind?: 'official' | 'media'
  title: string
  titleZh?: string
  industryIds?: string[]
  newsTypes?: string[]
  campaignId?: string
  lastCheckedAt?: string
  reviewedAt?: string
  endDate?: string
  expectedOn?: string
  announcedOn?: string
  acquisition?: string
  variants?: string[]
  quantity?: string
  timeline?: { title: string; date: string; url: string }[]
  summaryZh?: string
  priority?: 'consumer' | 'archive'
  ingest?: 'automatic' | 'editorial'
  regions?: string[]
  publishedOn?: string
  references?: { sourceId: string; name: string; url: string; title: string; ingest?: string }[]
  category: Category
  url: string
  publishedAt: string | null
  firstSeenAt: string
  eventDate: string | null
  city?: '上海' | '北京'
  imageUrl?: string
  imageAlt?: string
  imageLicense?: string
  imageCredit?: string
}
export const displayTitle = (article: Article) => article.titleZh || article.title
export const publication = (article: Article) => article.publishedAt ?? article.publishedOn ?? null
export const articleBrands = (article: Article) => article.brandIds ?? [article.brandId]
export const sourceLabel = (article: Article) => article.sourceKind === 'media' ? '媒体报道' : '官方公告'

export interface Snapshot {
  schemaVersion: 1
  lastSuccessfulCheckAt: string | null
  articles: Article[]
  checks: Record<string, { status: 'success' | 'error'; checkedAt: string; lastSuccessAt?: string; error?: string; brandIds?: string[]; pages?: number; matched?: number; pageWarning?: string }>
}

export function monitoring(brandId: string, snapshot: Snapshot | null) {
  const related = sources.filter(source => source.status === 'verified_auto' &&
    (source.brandId === brandId || snapshot?.checks[source.id]?.brandIds?.includes(brandId)))
  if (!related.length) return '暂无可用数据源'
  const healthy = related.filter(source => {
    const check = snapshot?.checks[source.id]
    return check?.status === 'success' && Date.now() - Date.parse(check.checkedAt) < 24 * 3600_000
  })
  const failed = related.some(source => snapshot?.checks[source.id]?.status === 'error')
  if (!healthy.length && (failed || related.some(source => snapshot?.checks[source.id]?.lastSuccessAt))) return '采集异常'
  if (healthy.length === related.length && healthy.some(source => source.brandId === brandId)) return '正常监控'
  return '部分覆盖'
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
      && (item.references === undefined || Array.isArray(item.references) && item.references.every(ref => ref && typeof ref.name === 'string' && typeof ref.url === 'string' && httpsLink(ref.url)))
      && (item.regions === undefined || Array.isArray(item.regions) && item.regions.every(region => typeof region === 'string'))
      && (item.titleZh === undefined || typeof item.titleZh === 'string')
      && (item.summaryZh === undefined || typeof item.summaryZh === 'string')
      && (item.publishedOn === undefined || item.publishedOn === null || typeof item.publishedOn === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(item.publishedOn))
      && typeof item.sourceId === 'string' && typeof item.sourceName === 'string'
      && typeof item.title === 'string' && typeof item.url === 'string' && httpsLink(item.url)
      && types.some(type => type.id === item.category)
      && nullableDate(item.publishedAt) && validDate(item.firstSeenAt)
      && (item.eventDate === null || (validDate(item.eventDate) && /^\d{4}-\d{2}-\d{2}$/.test(item.eventDate))))
}
