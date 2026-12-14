import { useState, type ReactNode } from 'react'
import { ArrowRight, ArrowUpRight, Bookmark, CalendarDays, ChevronLeft, ChevronRight, LayoutGrid, List } from 'lucide-react'
import { Button } from './components/button'
import { EditionMark } from './EditionMark'
import { RecommendationSettings } from './RecommendationControls'
import { diverse, industries, inShanghaiWeek, itemIndustries, itemTypes, newsTypes, preferred, regionScope, score, todayInShanghai, useConsumerPreferences } from './recommendations'
import { articleBrands, brands, brandsById, dateLabel, httpsLink, sourceLabel, displayTitle, publication, type Article, typeLabel } from './data'

interface Props {
  latestCheck?: string | null
  articles: Article[]
  following: string[]
  saved: string[]
  onSave: (id: string) => void
  view: 'magazine' | 'compact'
  setView: (view: 'magazine' | 'compact') => void
  followAction: ReactNode
}

function articleDate(article: Article) {
  return publication(article) ? dateLabel(publication(article)) : `发现于 ${dateLabel(article.firstSeenAt)}`
}

function Source({ article }: { article: Article }) {
  return <div className="editorial-byline"><span>{sourceLabel(article)}</span><span>{article.sourceName}</span><time dateTime={publication(article) ?? article.firstSeenAt}>{articleDate(article)}</time></div>
}

function Headline({ article }: { article: Article }) {
  return <a href={httpsLink(article.url)} target="_blank" rel="noreferrer" title={article.title !== displayTitle(article) ? article.title : undefined}>{displayTitle(article)}</a>
}

function StoryFacts({ article, compact = false }: { article: Article; compact?: boolean }) {
  const brands = articleBrands(article).map(id => brandsById.get(id)?.name).filter(Boolean)
  return <>
    {article.summaryZh && !compact && !/^(活动或发售日期|适用地区)/.test(article.summaryZh) && <p className="article-summary">{article.summaryZh}</p>}
    {(article.eventDate || article.regions?.length || article.ingest === 'editorial' || brands.length > 1) && <div className="editorial-byline story-facts">
      {!compact && brands.length > 1 && <span>{brands.join(' × ')}</span>}
      {article.eventDate && <span>日期 {dateLabel(article.eventDate)}</span>}
      {article.regions?.length ? <span>{article.regions.join(' · ')}</span> : null}
      {article.expectedOn && !article.eventDate ? <span>第三方预告 · 待核实</span> : article.reviewedAt && <span>人工核实</span>}
      {article.ingest === 'automatic' && (article.references?.length ?? 0) > 1 && <span>{article.references!.length} 篇资料</span>}
    </div>}
  </>
}

function Save({ article, saved, onSave }: { article: Article; saved: string[]; onSave: (id: string) => void }) {
  const active = saved.includes(article.id)
  return <Button variant="ghost" size="icon" aria-pressed={active} aria-label={active ? '取消收藏' : '收藏资讯'} onClick={() => onSave(article.id)}>
    <Bookmark size={16} fill={active ? 'currentColor' : 'none'} />
  </Button>
}

function DeskHeading({ title, href, label }: { title: string; href?: string; label?: string }) {
  return <div className="desk-heading"><h2>{title}</h2>{href && <a href={href}>{label} <ArrowRight size={14} /></a>}</div>
}

export function EditorialHome({ latestCheck, articles, following, saved, onSave, view, setView, followAction }: Props) {
  const [followingOnly, setFollowingOnly] = useState(false)
  const [category, setCategory] = useState('')
  const [industry, setIndustry] = useState('')
  const [brand, setBrand] = useState('')
  const [region, setRegion] = useState('')
  const [days, setDays] = useState('')
  const [preferences, setPreferences] = useConsumerPreferences()
  const [focusIndex, setFocusIndex] = useState(0)
  const today = todayInShanghai()
  const followed = new Set(following)
  const personal = articles.filter(article => articleBrands(article).some(id => followed.has(id)))
  const edition = followingOnly ? personal : articles
  const oldest = Date.now() - Number(days) * 86_400_000
  const visible = edition.filter(article => {
    const market = regionScope(article)
    return preferred(article, preferences, category)
      && (!industry || itemIndustries(article).includes(industry))
      && (!brand || articleBrands(article).includes(brand))
      && (!region || (region === 'unknown' ? !market.domestic && !market.international :
        region === 'domestic' ? market.domestic : market.international))
      && (!days || Date.parse(article.firstSeenAt) >= oldest)
  }).sort((a, b) => score(b, preferences) - score(a, preferences) || b.firstSeenAt.localeCompare(a.firstSeenAt))
  const todayArticles = visible.filter(article => article.eventDate === today && itemTypes(article).some(type => ['launch', 'limited', 'collab'].includes(type)))
  const todayIds = new Set(todayArticles.map(article => article.id))
  const focusStories = diverse([...todayArticles, ...visible.filter(article => !todayIds.has(article.id))], 5, 2)
  const index = Math.min(focusIndex, Math.max(0, focusStories.length - 1))
  const lead = focusStories[index]
  const initialLead = focusStories[0]
  const changeScope = (next: boolean) => { setFollowingOnly(next); setFocusIndex(0) }
  const changeCategory = (next: string) => { setCategory(next); setFocusIndex(0) }
  const remaining = visible.filter(article => article.id !== initialLead?.id)
  const highlights = diverse(remaining.filter(article => itemTypes(article).includes('collab') && inShanghaiWeek(article, today)), 3, 2)
  const releases = diverse(remaining.filter(article => itemTypes(article).includes('limited')), 3, 2)
  const shopping = diverse(remaining.filter(article => itemIndustries(article).some(id => id === 'shopping' || id === 'toys')), 3, 2)
  const scheduleDate = (article: Article) => {
    if (article.eventDate) return article.eventDate
    if (!article.expectedOn) return ''
    return [article.expectedOn, ...(article.timeline ?? []).filter(phase => phase.title.includes('待核实')).map(phase => phase.date)]
      .filter(day => day > today).sort()[0] ?? ''
  }
  const upcoming = diverse(visible.filter(article => scheduleDate(article) > today)
    .sort((a, b) => scheduleDate(a).localeCompare(scheduleDate(b))), 3, 2)
  const recentBrands = [...new Set(visible.flatMap(articleBrands).filter(id => followed.has(id)))].slice(0, 5)
  const weekly = personal.filter(article => preferred(article, preferences, '') && Date.now() - Date.parse(article.firstSeenAt) <= 7 * 86400_000)
  const archive = '#news?' + new URLSearchParams({ ...(followingOnly ? { following: '1' } : {}), ...(brand ? { brand } : {}) })
  const pool = view === 'magazine' ? remaining : visible
  const recent = diverse(pool, 22).sort((a, b) =>
    (publication(b) ?? b.reviewedAt ?? b.firstSeenAt).localeCompare(publication(a) ?? a.reviewedAt ?? a.firstSeenAt))
  const stream = diverse(recent, 14, 3, true)
  const selection = Boolean(category || industry || brand || region || days || followingOnly)
  const reset = () => {
    setCategory(''); setIndustry(''); setBrand(''); setRegion(''); setDays(''); changeScope(false)
  }
  const lastSync = latestCheck && dateLabel(latestCheck, '未知', true)
  const stale = latestCheck && Date.now() - Date.parse(latestCheck) > 24 * 3600_000
  const weekday = new Intl.DateTimeFormat('zh-CN', { weekday: 'long', timeZone: 'Asia/Shanghai' }).format(new Date())
  const facetBrands = [...new Set(edition.flatMap(articleBrands))].map(id => brands.find(item => item.id === id)).filter(item => item !== undefined)
    .sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))

  return <div className="editorial">
    <div className="editorial-masthead">
      <div className="edition-title"><h1>消费情报</h1><div className="edition-date">
        <p>{dateLabel(today)} · {weekday}</p>
        {lastSync && <a href="#sources" className={stale ? 'past-sync' : ''}>上次检查 {lastSync.slice(5)} <ArrowUpRight size={12} /></a>}
      </div></div>
      <div className="layout-picker" role="group" aria-label="资讯视图">
        <Button variant="ghost" aria-label="杂志" aria-pressed={view === 'magazine'} onClick={() => setView('magazine')}><LayoutGrid size={16} /><span className="view-text">杂志</span></Button>
        <Button variant="ghost" aria-label="列表" aria-pressed={view === 'compact'} onClick={() => setView('compact')}><List size={16} /><span className="view-text">列表</span></Button>
      </div>
    </div>
    <div className="editorial-toolbar">
      <div className="edition-picker" role="group" aria-label="首页资讯范围">
        <button aria-pressed={!followingOnly} onClick={() => changeScope(false)}>全部资讯</button>
        <button aria-pressed={followingOnly} onClick={() => changeScope(true)}>我的关注</button>
      </div>
      <div className="edition-categories" role="group" aria-label="资讯分类">
        {[{ id: '', label: '所有分类' }, ...newsTypes].map(item => <button key={item.id} aria-pressed={category === item.id} onClick={() => changeCategory(item.id)}>{item.label}</button>)}
      </div>
    </div>
    <div className="filter-deck"><div className="industry-strip" role="group" aria-label="行业分类">
      {[{ id: '', label: '全部行业' }, ...industries].map(item =>
        <button key={item.id} aria-pressed={industry === item.id} onClick={() => { setIndustry(item.id); setFocusIndex(0) }}>{item.label}</button>)}
    </div>
    <div className="consumer-facets">
      <select aria-label="品牌筛选" value={brand} onChange={event => { setBrand(event.target.value); setFocusIndex(0) }}>
        <option value="">所有品牌</option>{facetBrands.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
      <select aria-label="地区筛选" value={region} onChange={event => { setRegion(event.target.value); setFocusIndex(0) }}>
        <option value="">所有地区</option><option value="domestic">中国大陆</option><option value="international">海外及全球</option><option value="unknown">地区未知</option>
      </select>
      <select aria-label="时间范围" value={days} onChange={event => { setDays(event.target.value); setFocusIndex(0) }}>
        <option value="">所有时间</option><option value="7">近 7 天发现</option><option value="30">近 30 天发现</option>
      </select>
      {selection && <button className="clear-filters" onClick={reset}>清除筛选</button>}
      <RecommendationSettings value={preferences} onChange={value => { setPreferences(value); setFocusIndex(0) }} />
    </div></div>
    <div className={`newsdesk ${view}`}>
      {view === 'magazine' && lead && <section className="desk-feature" aria-label="重点资讯">
        <div className="desk-heading">
          <h2>{todayIds.has(lead.id) ? '今日发售' : '重点资讯'}</h2>
          {focusStories.length > 1 && <div className="desk-pagination" role="group" aria-label="重点资讯翻页">
            <Button variant="ghost" size="icon" aria-label="上一条重点" disabled={index === 0} onClick={() => setFocusIndex(index - 1)}><ChevronLeft size={16} /></Button>
            <span aria-live="polite" aria-atomic="true">{index + 1} / {focusStories.length}</span>
            <Button variant="ghost" size="icon" aria-label="下一条重点" disabled={index === focusStories.length - 1} onClick={() => setFocusIndex(index + 1)}><ChevronRight size={16} /></Button>
          </div>}
        </div>
        <article data-article-id={lead.id} className={`lead-story cover-${index % 3}`}>
          {!lead.imageLicense && <EditionMark index={index} />}
          {lead.imageUrl && lead.imageLicense && httpsLink(lead.imageLicense) && httpsLink(lead.imageUrl) && <img src={lead.imageUrl} alt={lead.imageAlt ?? ''} />}
          <div className="lead-copy" aria-live="polite">
            <div className="lead-label"><b>{String(index + 1).padStart(2, '0')}</b><span />{industries.find(i => itemIndustries(lead).includes(i.id))?.label ?? '焦点'} · {typeLabel(lead.category)}<Save article={lead} saved={saved} onSave={onSave} /></div>
            <h3><Headline article={lead} /></h3>
            <Source article={lead} />
            <StoryFacts article={lead} />
            {lead.references && lead.references.length > 1 && <div className="article-references">{lead.references.filter((ref, i, refs) => i === refs.findIndex(other => other.sourceId === ref.sourceId)).slice(0, 3).map(ref => <a href={httpsLink(ref.url)} target="_blank" rel="noreferrer" key={ref.url}>{ref.name} <ArrowUpRight size={12} /></a>)}</div>}
            <div className="lead-actions"><a className="lead-original" href={`#campaign?id=${encodeURIComponent(lead.id)}`}>活动详情 <ArrowRight size={15} /></a>
            <a className="lead-original" href={httpsLink(lead.url)} target="_blank" rel="noreferrer">阅读原文 <ArrowUpRight size={15} /></a></div>
          </div>
        </article>
        {highlights.length > 0 && <div className="desk-roundup"><DeskHeading title="本周联名" href="#news?category=collab" label="更多" />
          {highlights.map(article => <article key={article.id}><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
        {releases.length > 0 && <div className="desk-roundup"><DeskHeading title="限定周边" href="#news?category=limited" label="更多" />
          {releases.map(article => <article key={article.id}><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
        {shopping.length > 0 && <div className="desk-roundup"><DeskHeading title="生活购物与潮玩" href="#brands" label="品牌库" />
          {shopping.map(article => <article key={article.id}><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
      </section>}
      <section className="latest desk-stream">
        <DeskHeading title="最近更新" href={archive} label="资讯归档" />
        {stream.length ? <div className="desk-articles">{stream.map(article => <article className="article-row" data-article-id={article.id} key={article.id}>
          <div>
            <div className="desk-kicker"><b>{typeLabel(article.category)}</b><span>{industries.filter(i => itemIndustries(article).includes(i.id)).slice(0, 2).map(i => i.label).join(' · ')}</span></div>
            <h3><a href={`#campaign?id=${encodeURIComponent(article.id)}`}>{displayTitle(article)}</a></h3>
            <StoryFacts article={article} compact />
            <div className="stream-source"><Source article={article} /><a className="detail-link" target="_blank" rel="noreferrer" aria-label={`阅读原文 · ${displayTitle(article)}`} href={httpsLink(article.url)}>原文 <ArrowUpRight size={12} /></a></div>
          </div>
          <Save article={article} saved={saved} onSave={onSave} />
        </article>)}</div> : <div className="desk-empty">
          {!visible.length ? (followingOnly ? '关注的品牌暂无匹配资讯' : '暂无匹配资讯') : '更多动态将在这里更新'}
          {followingOnly && !visible.length && <button onClick={() => changeScope(false)}>查看全部资讯 <ArrowRight size={14} /></button>}
        </div>}
      </section>
      <aside className="desk-side" aria-label="关注、发售与分类">
        <section className="desk-follow">
          <DeskHeading title="我的关注" href="#brands?following=1" label="品牌库" />
          <div className="desk-follow-body">
            {following.length > 0 ? <p>已关注 <strong>{following.length}</strong> 个品牌</p> : <p>选择想持续关注的品牌</p>}
            {weekly.length > 0 && <button className="weekly-link" onClick={() => { reset(); changeScope(true); setDays('7') }}>近 7 天发现 {weekly.length} 条 <ArrowRight size={13} /></button>}
            {recentBrands.length > 0 && <div className="follow-tags">{recentBrands.map(id => <a href={`#news?brand=${encodeURIComponent(id)}`} key={id}>{brandsById.get(id)?.name ?? id}</a>)}</div>}
            {followAction}
          </div>
        </section>
        <section>
          <DeskHeading title="即将发售" href="#calendar" label="日历" />
          {upcoming.length > 0 ? <ul className="desk-dates">{upcoming.map(article => <li key={article.id}><time dateTime={scheduleDate(article)}>{scheduleDate(article).slice(5).replace('-', '/')}<small>{article.eventDate ? '发售 / 活动' : '待核实'}</small></time><a href={`#campaign?id=${encodeURIComponent(article.id)}`}>{displayTitle(article)}</a></li>)}</ul> :
            <a className="calendar-entry" href="#calendar"><CalendarDays size={16} /> 查看发售与活动日历 <ArrowUpRight size={14} /></a>}
        </section>
        <section>
          <DeskHeading title="按主题浏览" />
          <div className="desk-categories">{[
            { name: '热门联名', href: '#news?category=collab' }, { name: '全球新品', href: '#news?category=launch' },
            { name: '限定周边', href: '#news?category=limited' }, { name: '上海 · 北京线下活动', href: '#news?category=event&local=1' },
          ].map(item => <a href={item.href} key={item.href}>{item.name}<ArrowUpRight size={14} /></a>)}</div>
        </section>
      </aside>
    </div>
  </div>
}
