import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import Fuse from 'fuse.js'
import {
  Activity, ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, Bell, Bookmark,
  CalendarDays, ChevronLeft, ChevronRight, Grid2X2, House,
  Layers2, Moon, Plus, Radar, Search, Sun, X, Check, PackageOpen, LoaderCircle,
} from 'lucide-react'
import { itemTypes } from './recommendations'
import { CampaignDetail } from './CampaignDetail'
import { EditorialHome } from './EditorialHome'
import { Button } from './components/button'
import { brands, categories, sources, types, brandsById, dateLabel, httpsLink, isSnapshot, typeLabel, articleBrands, sourceLabel, displayTitle, publication, monitoring, type Article, type Brand, type Snapshot } from './data'

const nav = [
  { id: 'home', label: '首页', icon: House },
  { id: 'news', label: '资讯', icon: Layers2 },
  { id: 'calendar', label: '日历', icon: CalendarDays },
  { id: 'brands', label: '品牌库', icon: Grid2X2 },
] as const
type Page = (typeof nav)[number]['id'] | 'saved' | 'sources' | 'campaign'
const pageTitles: Record<Page, string> = { home: '首页', news: '资讯归档', calendar: '发售与活动日历', brands: '品牌库', sources: '信息源', saved: '我的收藏', campaign: '活动详情' }
const selectedBrandIds = brands.filter(brand => brand.enabled).map(brand => brand.id)
function useStored<T extends string | string[]>(key: string, initial: T) {
  const [state, setState] = useState<T>(() => {
    try {
      const value: unknown = JSON.parse(localStorage.getItem('brand-radar.' + key) ?? 'null')
      if (typeof initial === 'string') return (typeof value === 'string' ? value : initial) as T
      if (Array.isArray(value) && value.every(item => typeof item === 'string')) return value as T
    } catch { /* Storage is optional. */ }
    return initial
  })
  useEffect(() => {
    try { localStorage.setItem('brand-radar.' + key, JSON.stringify(state)) } catch { /* Storage is optional. */ }
  }, [key, state])
  return [state, setState] as const
}

function route() {
  const [id, search] = location.hash.slice(1).split('?')
  return { page: (nav.some(item => item.id === id) || id === 'saved' || id === 'sources' || id === 'campaign' ? id : 'home') as Page, params: new URLSearchParams(search) }
}

function path(page: Page, params?: Record<string, string>) {
  const query = params && new URLSearchParams(params).toString()
  return '#' + page + (query ? '?' + query : '')
}

function useSnapshot() {
  const [state, setState] = useState<{ data: Snapshot | null; loading: boolean; error: boolean }>({ data: null, loading: true, error: false })
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setState(previous => ({ ...previous, loading: true, error: false }))
    fetch(import.meta.env.BASE_URL + 'data/snapshot.json', { signal: controller.signal, cache: 'no-cache' })
      .then(async response => {
        if (!response.ok) throw new Error('Snapshot unavailable')
        const data: unknown = await response.json()
        if (!isSnapshot(data)) throw new Error('Invalid snapshot')
        setState({ data, error: false, loading: false })
      })
      .catch(() => {
        if (!controller.signal.aborted) setState(previous => ({ ...previous, loading: false, error: true }))
      })
    return () => controller.abort()
  }, [attempt])
  useEffect(() => {
    const refresh = () => { if (document.visibilityState === 'visible') setAttempt(n => n + 1) }
    const timer = window.setInterval(refresh, 15 * 60 * 1000)
    document.addEventListener('visibilitychange', refresh)
    return () => { window.clearInterval(timer); document.removeEventListener('visibilitychange', refresh) }
  }, [])
  return { ...state, retry: () => setAttempt(n => n + 1) }
}

function useRoute() {
  const [current, setCurrent] = useState(route)
  useEffect(() => {
    const update = () => { setCurrent(route()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return current
}

function toggle(items: string[], id: string) {
  return items.includes(id) ? items.filter(item => item !== id) : [...items, id]
}

function SectionTitle({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return <div className="section-title"><h2>{icon}{title}</h2>{children}</div>
}

function Empty({ title, detail }: { title: string; detail: string }) {
  return <div className="empty"><PackageOpen size={24} aria-hidden="true" /><div><strong>{title}</strong><p>{detail}</p></div></div>
}

function ArticleList({ items, saved, onSave, empty }: { items: Article[]; saved: string[]; onSave: (id: string) => void; empty: ReactNode }) {
  if (!items.length) return <>{empty}</>
  return <div className="article-list">{items.map(article => (
    <article key={article.id} className="article-row">
      <div className="article-content">
        <div className="article-meta"><span>{typeLabel(article.category)}</span>{articleBrands(article).map(id => brandsById.get(id)?.name ?? id).join(' · ')} · {sourceLabel(article)}</div>
        <h3><a href={httpsLink(article.url)} target="_blank" rel="noreferrer">{displayTitle(article)} <ArrowUpRight size={15} /></a></h3>
        <a className="detail-link" href={path('campaign', { id: article.id })}>活动详情 <ArrowRight size={12} /></a>
        {article.summaryZh && <p className="article-summary">{article.summaryZh}</p>}
        <div className="article-dates"><span>来源 {article.sourceName}</span><span>发布 {dateLabel(publication(article))}</span><span>发现 {dateLabel(article.firstSeenAt, '未知', true)}</span>{article.eventDate && <span>日期 {dateLabel(article.eventDate)}</span>}
          {article.regions?.length ? <span>{article.regions.join(' · ')}</span> : null}
          {article.ingest === 'editorial' && <span>人工核实</span>}
        </div>
        {article.references && article.references.length > 1 && <div className="article-references">{article.references.map(ref => <a key={ref.url} href={httpsLink(ref.url)} target="_blank" rel="noreferrer">{ref.name} <ArrowUpRight size={12} /></a>)}</div>}
      </div>
      <Button size="icon" variant="ghost" aria-label={saved.includes(article.id) ? '取消收藏' : '收藏资讯'} aria-pressed={saved.includes(article.id)} onClick={() => onSave(article.id)}><Bookmark size={17} fill={saved.includes(article.id) ? 'currentColor' : 'none'} /></Button>
    </article>
  ))}</div>
}

function Filters({ selected, onSelect }: { selected: string; onSelect: (id: string) => void }) {
  return <div className="filters" aria-label="资讯分类">{[{ id: '', label: '所有分类' }, ...types].map(item =>
    <button key={item.id} type="button" className={selected === item.id ? 'active' : ''} aria-pressed={selected === item.id} onClick={() => onSelect(item.id)}>{item.label}</button>
  )}</div>
}

const dayKey = (year: number, month: number, day: number) => `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`
function Calendar({ articles, compact = false }: { articles: Article[]; compact?: boolean }) {
  const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
  const [currentYear, currentMonth] = today.split('-').map(Number)
  const [monthOffset, setMonthOffset] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const current = new Date(Date.UTC(currentYear, currentMonth - 1 + monthOffset, 1))
  const year = current.getUTCFullYear()
  const month = current.getUTCMonth()
  const first = (current.getUTCDay() + 6) % 7
  const count = new Date(Date.UTC(year, month + 1, 0)).getUTCDate()
  const monthArticles = articles.filter(article => article.eventDate?.startsWith(dayKey(year, month, 1).slice(0, 7)))
  const visible = monthArticles.filter(article => !selected || article.eventDate === selected).sort((a, b) => a.eventDate!.localeCompare(b.eventDate!))
  const move = (amount: number) => { setMonthOffset(offset => offset + amount); setSelected(null) }
  return <div className={compact ? 'calendar compact' : 'calendar'}>
    <div className="month"><strong>{year} 年 {month + 1} 月</strong><div>
      <Button variant="ghost" size="icon" aria-label="上个月" onClick={() => move(-1)}><ChevronLeft size={17} /></Button>
      <Button variant="ghost" size="icon" aria-label="下个月" onClick={() => move(1)}><ChevronRight size={17} /></Button>
    </div></div>
    <div className="calendar-grid">
      {'一二三四五六日'.split('').map(day => <span className="weekday" key={day}>{day}</span>)}
      {Array.from({ length: first }, (_, i) => <span key={'offset' + i} />)}
      {Array.from({ length: count }, (_, i) => {
        const key = dayKey(year, month, i + 1)
        const hasEvent = monthArticles.some(article => article.eventDate === key)
        return <button key={key} type="button" className={`${key === today ? 'today' : ''} ${hasEvent ? 'has-event' : ''}`} aria-label={key + (hasEvent ? ' 有活动' : '')} aria-current={key === today ? 'date' : undefined} aria-pressed={selected === key} onClick={() => setSelected(key === selected ? null : key)}>{i + 1}</button>
      })}
    </div>
    <div className="calendar-events">{selected && <strong>{selected}</strong>}
      {visible.length ? visible.map(article => <a key={article.id} href={httpsLink(article.url)} target="_blank" rel="noreferrer"><span>{article.eventDate}</span>{displayTitle(article)}<ArrowUpRight size={14} /></a>) : <p>{selected ? '当天暂无已核验的活动。' : '本月暂无已核验的活动。'}</p>}
    </div>
  </div>
}

function BrandCard({ brand, following, onFollow, snapshot }: { brand: Brand; following: boolean; onFollow: () => void; snapshot: Snapshot | null }) {
  const linked = sources.filter(source => source.brandId === brand.id && (source.siteUrl || ['verified_auto', 'verified_link'].includes(source.status)))
  return <article className="brand-card">
    <div className="brand-mark" aria-hidden="true">{Array.from(brand.name).slice(0, 2).join('').toUpperCase()}</div>
    <div><h3><a className="brand-profile" href={path("news", { brand: brand.id })}>{brand.name}</a></h3><p>{brand.category} · {brand.market_priority.join(' / ')}</p>
      <p>{monitoring(brand.id, snapshot)}</p>
      {linked.map(source => <a key={source.id} href={httpsLink(source.siteUrl ?? source.url)} target="_blank" rel="noreferrer">{source.name} <ArrowUpRight size={12} /></a>)}
    </div>
    <Button variant="outline" size="small" aria-label={(following ? '取消关注 ' : '关注 ') + brand.name} aria-pressed={following} onClick={onFollow}>{following ? <Check size={14} /> : <Plus size={14} />}{following ? '已关注' : '关注'}</Button>
  </article>
}

function SourceList({ snapshot }: { snapshot: Snapshot | null }) {
  const [filter, setFilter] = useState('')
  const [query, setQuery] = useState('')
  const statusLabels: Record<string, string> = { verified_auto: '已验证 · 自动采集', verified_link: '已验证 · 仅提供入口', unavailable: '暂不可访问', unverified: '尚未验证' }
  const rows = [
    ...sources.map(source => ({
      ...source,
      url: source.siteUrl ?? (['verified_auto', 'verified_link'].includes(source.status) ? source.url : null),
      brandName: source.brandId ? brandsById.get(source.brandId)?.name ?? source.brandId : '垂直媒体',
    })),
    ...brands.flatMap(brand => brand.source_candidates.map((candidate, index) => ({
      id: brand.id + '-candidate-' + index,
      brandName: brand.name,
      name: candidate.type_hint,
      url: null,
      note: '候选渠道待核验',
      status: 'unverified',
      kind: 'official',
    }))),
  ]
  const results = rows.filter(row => (!filter || filter === row.status) && (row.brandName + ' ' + row.name).toLowerCase().includes(query.trim().toLowerCase()))
  return <>
    <div className="controls"><label><Search size={16} /><input aria-label="筛选信息源" placeholder="搜索品牌或渠道" value={query} onChange={event => setQuery(event.target.value)} /></label>
      <select value={filter} aria-label="核验状态" onChange={event => setFilter(event.target.value)}><option value="">所有状态</option>{Object.entries(statusLabels).map(([value, name]) => <option value={value} key={value}>{name}</option>)}</select>
    </div>
    <div className="sources-summary"><Activity size={16} /> 最后成功检查 {dateLabel(snapshot?.lastSuccessfulCheckAt, '暂无成功记录', true)} <span>{sources.filter(source => source.status === 'verified_auto').length} 个自动源 · {results.length} 条渠道记录</span></div>
    {results.length ? <div className="source-table">{results.map(row => {
      const check = snapshot?.checks[row.id]
      const link = row.url && httpsLink(row.url)
      return <article key={row.id}><div><h3>{row.brandName}</h3><p>{row.kind === 'media' ? '媒体来源' : '品牌官方'} · {link ? <a href={link} target="_blank" rel="noreferrer">{row.name} <ArrowUpRight size={14} /></a> : row.name}</p></div>
        <b className={'source-badge ' + row.status}>{statusLabels[row.status]}</b>
        <p>{row.note}{check && <><br />检查 {dateLabel(check.checkedAt, '未知', true)} · {check.status === 'success' ? '成功' : `失败（${check.error ?? '未知'}）`}<br />成功 {dateLabel(check.lastSuccessAt, '暂无', true)}
          {check.status === 'success' && <><br />本轮匹配 {check.matched ?? 0} 条{check.pages ? ` · 检查 ${check.pages} 页` : ''}</>}
          {check.pageWarning && <><br />部分历史页未检查（{check.pageWarning}）</>}</>}</p>
      </article>
    })}</div> : <Empty title="未找到信息源" detail="试试其他关键词或核验状态。" />}
  </>
}

function SearchDialog({ articles, dialog }: { articles: Article[]; dialog: React.RefObject<HTMLDialogElement | null> }) {
  const [query, setQuery] = useState('')
  const brandSearch = useMemo(() => new Fuse(brands, { keys: ['name', 'aliases', 'category'], threshold: 0.32 }), [])
  const itemSearch = useMemo(() => new Fuse(articles.map(article => ({ ...article, brand: articleBrands(article).map(id => brandsById.get(id)?.name).filter(Boolean).join(' '), label: typeLabel(article.category) })), { keys: ['titleZh', 'title', 'summaryZh', 'sourceName', 'brand', 'label'], threshold: 0.34 }), [articles])
  const term = query.trim()
  const foundBrands = term ? brandSearch.search(term, { limit: 6 }) : []
  const foundItems = term ? itemSearch.search(term, { limit: 6 }) : []
  return <dialog ref={dialog} className="search-dialog" onClose={() => setQuery('')} aria-labelledby="global-search-title">
    <div className="dialog-control"><Search size={21} /><input id="global-search-title" aria-label="搜索品牌与资讯" placeholder="搜索品牌与资讯…" value={query} onChange={event => setQuery(event.target.value)} autoFocus />
      <Button size="icon" variant="ghost" aria-label="关闭搜索" onClick={() => dialog.current?.close()}><X size={19} /></Button>
    </div>
    <div className="search-results">
      {!term && <p>输入品牌名称、别名或资讯关键词。</p>}
      {term && !foundBrands.length && !foundItems.length && <p>没有匹配结果。</p>}
      {foundBrands.length > 0 && <><h3>品牌</h3>{foundBrands.map(({ item }) => <a key={item.id} href={path('brands', { q: item.name })} onClick={() => dialog.current?.close()}>{item.name}<small>{item.category}</small><ArrowRight size={16} /></a>)}</>}
      {foundItems.length > 0 && <><h3>资讯</h3>{foundItems.map(({ item }) => <a key={item.id} href={path('news', { article: item.id })} onClick={() => dialog.current?.close()}>{displayTitle(item)}<ArrowRight size={16} /></a>)}</>}
    </div>
  </dialog>
}

export function App() {
  const { page, params } = useRoute()
  const { data, loading, error, retry } = useSnapshot()
  const [saved, setSaved] = useStored<string[]>('saved', [])
  const [following, setFollowing] = useStored<string[]>('following', selectedBrandIds)
  const [view, setView] = useStored<'magazine' | 'compact'>('editorial-view', 'magazine')
  const [theme, setTheme] = useStored<'system' | 'dark' | 'light'>('theme', 'system')
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches)
  const dark = theme === 'system' ? systemDark : theme === 'dark'
  const dialog = useRef<HTMLDialogElement>(null)
  const articles = useMemo(() => [...(data?.articles ?? [])].sort((a, b) =>
    (publication(b) ?? b.firstSeenAt).localeCompare(publication(a) ?? a.firstSeenAt)), [data])
  useEffect(() => {
    if (!data || !saved.length) return
    const remapped = saved.map(id => data.articles.find(item => item.mergedIds?.includes(id))?.id ?? id)
    if (remapped.some((id, i) => id !== saved[i])) setSaved([...new Set(remapped)])
  }, [data, saved, setSaved])
  const onSave = (id: string) => setSaved(items => toggle(items, id))
  const onFollow = (id: string) => setFollowing(items => toggle(items, id))
  const onFollowAll = () => setFollowing(items => [...new Set([...items, ...selectedBrandIds])])
  const allFollowing = selectedBrandIds.every(id => following.includes(id))
  const openSearch = () => { if (dialog.current && !dialog.current.open) dialog.current.showModal() }
  useEffect(() => {
    const media = matchMedia('(prefers-color-scheme: dark)')
    const change = () => setSystemDark(media.matches)
    media.addEventListener('change', change)
    return () => media.removeEventListener('change', change)
  }, [])
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light' }, [dark])
  useEffect(() => {
    document.title = page === 'home' ? '品牌雷达 · Brand Radar' : pageTitles[page] + ' · 品牌雷达'
  }, [page])
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); openSearch() }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  return <>
    <header className="site-header"><div className="shell header-inner">
      <a className="wordmark" href="#home" aria-label="品牌雷达首页"><span className="logo"><Radar size={23} /></span><span><strong>品牌雷达</strong><small>BRAND RADAR</small></span></a>
      <nav aria-label="站点导航">{nav.map(({ id, label, icon: Icon }) => <a href={path(id)} key={id} aria-current={id === page ? 'page' : undefined}><Icon size={15} />{label}</a>)}</nav>
      <div className="header-tools">
        <Button variant="outline" className="search-trigger" onClick={openSearch} aria-label="打开全局搜索"><Search size={17} /><span>搜索</span><kbd>⌘ K</kbd></Button>
        <a className="tool-link" href="#saved" aria-label="我的收藏" aria-current={page === 'saved' ? 'page' : undefined}><Bookmark size={19} /></a>
        <Button variant="ghost" size="icon" aria-label={dark ? '切换浅色模式' : '切换深色模式'} onClick={() => setTheme(dark ? 'light' : 'dark')}>{dark ? <Sun size={19} /> : <Moon size={18} />}</Button>
      </div>
    </div></header>
    <main className="shell" id="main">
      {loading && !data && <div className="notice" role="status"><LoaderCircle size={16} className="spin" />正在读取资讯…</div>}
      {error && <div className="notice error" role="alert">资讯暂时无法载入。{data ? '正在显示上次载入的数据。' : '品牌库仍可浏览。'}<Button size="small" variant="outline" onClick={retry}>重试</Button></div>}
      {page === 'home' && <EditorialHome latestCheck={data?.lastSuccessfulCheckAt} articles={articles} saved={saved} following={following} onSave={onSave} view={view} setView={setView} followAction={!allFollowing && <FollowAll allFollowing={allFollowing} onFollowAll={onFollowAll} />} />}
      {page !== 'home' && <>
        <div className="page-heading"><a href="#home"><ArrowLeft size={15} /> 返回首页</a><h1>{page === 'news' && params.get('brand') && brandsById.has(params.get('brand')!) ? brandsById.get(params.get('brand')!)!.name + ' · 品牌动态' : pageTitles[page]}</h1></div>
        {page === 'news' && <News key={params.toString()} articles={params.get('following') === '1' ? articles.filter(article => articleBrands(article).some(id => following.includes(id))) : articles} saved={saved} onSave={onSave} params={params} />}
        {page === 'calendar' && <Calendar articles={articles} />}
        {page === 'campaign' && <CampaignRoute articles={articles} id={params.get('id')} />}

        {page === 'brands' && <BrandLibrary key={params.toString()} params={params} snapshot={data} following={following} allFollowing={allFollowing} onFollowAll={onFollowAll} onFollow={onFollow} />}
        {page === 'sources' && <SourceList snapshot={data} />}
        {page === 'saved' && <ArticleList items={articles.filter(item => saved.includes(item.id))} saved={saved} onSave={onSave} empty={<Empty title="暂无收藏" detail="在资讯列表中点击书签，随时回到感兴趣的原文。" />} />}
      </>}
    </main>
    <footer className="shell footer"><a className="wordmark" href="#home"><span className="logo"><Radar size={19} /></span><span><strong>品牌雷达</strong><small>BRAND RADAR</small></span></a><span>品牌资讯与官方来源索引</span><a href="#sources">信息源与采集状态 <ArrowUpRight size={13} /></a></footer>
    <SearchDialog articles={articles} dialog={dialog} />
  </>
}

interface FollowProps {
  following: string[]
  allFollowing: boolean
  onFollowAll: () => void
}

function FollowAll({ allFollowing, onFollowAll }: Omit<FollowProps, 'following'>) {
  return <Button variant="outline" onClick={onFollowAll} disabled={allFollowing}>
    {allFollowing ? <Check size={16} /> : <Plus size={16} />}
    {allFollowing ? `已关注全部 ${selectedBrandIds.length} 个品牌` : `一键关注全部 ${selectedBrandIds.length} 个品牌`}
  </Button>
}

function CampaignRoute({ articles, id }: { articles: Article[]; id: string | null }) {
  const article = articles.find(item => item.id === id || item.mergedIds?.includes(id ?? ''))
  return article ? <CampaignDetail article={article} /> : <Empty title="暂无该活动" detail="返回资讯归档查看其他动态。" />
}

function News({ articles, saved, onSave, params }: { articles: Article[]; saved: string[]; onSave: (id: string) => void; params: URLSearchParams }) {
  const [category, setCategory] = useState(params.get('category') ?? '')
  const [days, setDays] = useState('')
  const [query, setQuery] = useState('')
  const [articleId, setArticleId] = useState(params.get('article'))
  const index = useMemo(() => new Fuse(articles.map(article => ({ ...article, brand: articleBrands(article).map(id => brandsById.get(id)?.name).filter(Boolean).join(' ') })), { keys: ['titleZh', 'title', 'summaryZh', 'brand', 'sourceName'], threshold: 0.34 }), [articles])
  const matched = query.trim() ? index.search(query.trim()).map(result => result.item) : articles
  const cutoff = Date.now() - Number(days) * 86400_000
  const brandId = params.get('brand')
  const filtered = matched.filter(article => (!brandId || articleBrands(article).includes(brandId)) && (!params.has('local') || article.city === '上海' || article.city === '北京' || article.regions?.some(region => ['上海', '北京'].includes(region))) && (!articleId || articleId === article.id) && (!category || article.category === category || itemTypes(article).includes(category) ||
      (category === 'event' && itemTypes(article).some(tag => ['store', 'popup'].includes(tag))))
    && (!days || (publication(article) !== null && Date.parse(publication(article)!) >= cutoff)))
  return <>
    <div className="controls"><label><Search size={16} /><input aria-label="筛选资讯" placeholder="搜索标题、来源或品牌" value={query} onChange={event => { setArticleId(null); setQuery(event.target.value) }} /></label>
      <select aria-label="发布时间筛选" value={days} onChange={event => setDays(event.target.value)}><option value="">所有发布时间</option><option value="7">近 7 天发布</option><option value="30">近 30 天发布</option><option value="90">近 90 天发布</option></select>
      {articleId && <Button variant="outline" onClick={() => setArticleId(null)}>显示全部</Button>}
    </div>
    <Filters selected={category} onSelect={setCategory} />
    <ArticleList items={filtered} saved={saved} onSave={onSave} empty={<Empty title="暂无匹配资讯" detail="调整筛选条件，或在信息源页面查看采集状态。" />} />
  </>
}

function BrandLibrary({ params, following, allFollowing, onFollowAll, onFollow, snapshot }: FollowProps & { params: URLSearchParams; onFollow: (id: string) => void; snapshot: Snapshot | null }) {
  const [query, setQuery] = useState(params.get('q') ?? '')
  const [category, setCategory] = useState(params.get('category') ?? '')
  const [onlyFollowing, setOnlyFollowing] = useState(params.get('following') === '1')
  const index = useMemo(() => new Fuse(brands, { keys: ['name', 'aliases'], threshold: 0.3 }), [])
  const exact = brands.filter(brand => brand.name.toLowerCase() === query.trim().toLowerCase())
  const matched = !query.trim() ? brands : exact.length ? exact : index.search(query.trim()).map(result => result.item)
  const results = matched.filter(brand => (!category || brand.category_id === category) && (!onlyFollowing || following.includes(brand.id)))
  return <>
    <div className="controls"><label><Search size={16} /><input aria-label="筛选品牌" placeholder="搜索品牌名称或别名" value={query} onChange={event => setQuery(event.target.value)} /></label>
      <select aria-label="品牌分类" value={category} onChange={event => setCategory(event.target.value)}><option value="">所有品牌分类</option>{categories.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
      <Button variant="outline" aria-pressed={onlyFollowing} onClick={() => setOnlyFollowing(!onlyFollowing)}><Bell size={16} /> 只看关注</Button>
      <FollowAll allFollowing={allFollowing} onFollowAll={onFollowAll} />
    </div>
    <p className="results-count"><ArrowDown size={14} /> {results.length} 个品牌</p>
    {results.length ? <div className="brand-grid">{results.map(brand => <BrandCard key={brand.id} brand={brand} snapshot={snapshot} following={following.includes(brand.id)} onFollow={() => onFollow(brand.id)} />)}</div> : <Empty title={onlyFollowing ? '没有匹配的关注品牌' : '未找到品牌'} detail="调整搜索词或分类筛选。" />}
  </>
}
