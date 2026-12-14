import { useEffect, useState } from 'react'
import taxonomy from '../config/consumer-preferences.json'
import { articleBrands, brandsById, publication, type Article } from './data'

export const industries = taxonomy.industries
export const newsTypes = taxonomy.types
export type Preferences = { weights: Record<string, number>; enabled: string[] }
export const defaults: Preferences = {
  weights: Object.fromEntries(industries.map(({ id, weight }) => [id, weight])),
  enabled: newsTypes.filter(type => type.enabled).map(type => type.id),
}
const storageKey = 'brand-radar.consumer-preferences.v1'
const mapping: Record<string, string> = taxonomy.brandIndustries

export function useConsumerPreferences() {
  const [preferences, setPreferences] = useState<Preferences>(() => {
    try {
      const value = JSON.parse(localStorage.getItem(storageKey) || 'null') as Partial<Preferences> | null
      if (value) return {
        weights: Object.fromEntries(industries.map(({ id, weight }) => {
          const saved = value.weights?.[id]
          return [id, typeof saved === 'number' && Number.isFinite(saved) ? Math.max(0, Math.min(100, Math.round(saved))) : weight]
        })),
        enabled: Array.isArray(value.enabled) ? newsTypes.filter(type => value.enabled!.includes(type.id)).map(type => type.id) : defaults.enabled,
      }
    } catch { /* Settings remain usable without local storage. */ }
    return defaults
  })
  useEffect(() => {
    try { localStorage.setItem(storageKey, JSON.stringify(preferences)) } catch { /* Storage is optional. */ }
  }, [preferences])
  return [preferences, setPreferences] as const
}

export const itemIndustries = (item: Article) => item.industryIds ?? [...new Set(articleBrands(item)
  .map(id => brandsById.get(id)?.category_id)
  .flatMap(id => id && mapping[id] ? [mapping[id]] : []))]
export const itemTypes = (item: Article) => item.newsTypes ?? (item.priority === 'archive'
  ? ['general'] : [item.category === 'event' ? 'popup' : item.category])

const mainland = /中国大陆|中国内地|上海|北京|广州|深圳|成都|哈尔滨|南京|杭州|全国门店/
const international = /全球|海外|中国香港|中国台湾|中国澳门|日本|韩国|美国|英国|法国|新加坡|泰国|马来西亚|洛杉矶|纽约|东京|首尔|伦敦/
export function regionScope(item: Article) {
  const text = item.regions?.join(' ') ?? ''
  return { domestic: mainland.test(text), international: international.test(text) }
}

export function preferred(item: Article, preferences: Preferences, explicitType: string) {
  const types = itemTypes(item)
  if (explicitType) return types.includes(explicitType)
  if (types.includes('corporate') && !preferences.enabled.includes('corporate')) return false
  if (types.includes('general') && !preferences.enabled.includes('general')) return false
  return types.some(type => preferences.enabled.includes(type)) &&
    (itemIndustries(item).length === 0 || itemIndustries(item).some(industry => preferences.weights[industry] > 0))
}

export const todayInShanghai = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
const chinaDay = (timestamp: string) => timestamp.length === 10 ? timestamp : new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
}).format(new Date(timestamp))
export function inShanghaiWeek(item: Article, today = todayInShanghai()) {
  const published = publication(item)
  const day = item.eventDate ?? (published ? chinaDay(published) : null)
  if (!day) return false
  const monday = new Date(today + 'T12:00:00Z')
  monday.setUTCDate(monday.getUTCDate() - (monday.getUTCDay() + 6) % 7)
  const sunday = new Date(monday)
  sunday.setUTCDate(sunday.getUTCDate() + 6)
  return day >= monday.toISOString().slice(0, 10) && day <= sunday.toISOString().slice(0, 10)
}

export function score(item: Article, preferences: Preferences, now = Date.now()) {
  const tags = itemTypes(item)
  const weight = Math.max(0, ...itemIndustries(item).map(id => preferences.weights[id] ?? 0))
  const domestic = regionScope(item).domestic ? 14 : 0
  const when = publication(item) ?? item.eventDate ?? item.reviewedAt ?? item.firstSeenAt
  const age = Math.max(0, (now - Date.parse(when)) / 86_400_000)
  const penalty = (item.expectedOn && !item.eventDate ? 27 : 0) + (item.endDate && item.endDate < todayInShanghai() ? 100 : 0)
  return weight + domestic + (tags.includes('collab') ? 20 : 0) + (tags.includes('limited') ? 15 : 0)
    + Math.max(-95, 35 - age * 5) - penalty
}

export function diverse(items: Article[], limit: number, brandQuota = 3, mixIndustries = false) {
  const remaining = [...items]
  const selected: Article[] = []
  const counts = new Map<string, number>()
  while (selected.length < limit) {
    const recent = selected.slice(-2).map(articleBrands)
    const eligible = (item: Article) => articleBrands(item).every(id =>
      (counts.get(id) ?? 0) < brandQuota &&
      (recent.length < 2 || !recent.every(ids => ids.includes(id))))
    const last = selected.at(-1)
    const next = mixIndustries && last ? remaining.findIndex(item => eligible(item)
      && itemIndustries(item)[0] !== itemIndustries(last)[0]) : -1
    const at = next === -1 ? remaining.findIndex(eligible) : next
    if (at < 0) break
    const [item] = remaining.splice(at, 1)
    selected.push(item)
    for (const id of new Set(articleBrands(item))) counts.set(id, (counts.get(id) ?? 0) + 1)
  }
  return selected
}
