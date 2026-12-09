import { useState, type ReactNode } from 'react'
import { ArrowRight, ArrowUpRight, Bookmark, CalendarDays, ChevronLeft, ChevronRight, LayoutGrid, List, MapPin } from 'lucide-react'
import { Button } from './components/button'
import { articleBrands, brandsById, dateLabel, httpsLink, sourceLabel, displayTitle, publication, type Article, typeLabel, types } from './data'

interface Props {
  articles: Article[]
  following: string[]
  saved: string[]
  onSave: (id: string) => void
  view: 'magazine' | 'compact'
  setView: (view: 'magazine' | 'compact') => void
  followAction: ReactNode
}

const todayInShanghai = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
const shanghaiDay = (date: string) => dateLabel(date).replaceAll('/', '-')
const dateKey = (article: Article) => article.eventDate ?? (publication(article) ? shanghaiDay(publication(article)!) : '')
const rank = (category: Article['category']) => ({ collab: 0, launch: 1, limited: 2, event: 3 })[category]

function articleDate(article: Article) {
  return publication(article) ? dateLabel(publication(article)) : `发现于 ${dateLabel(article.firstSeenAt)}`
}

function Source({ article }: { article: Article }) {
  return <div className="editorial-byline"><span>{sourceLabel(article)}</span><span>{article.sourceName}</span><time dateTime={publication(article) ?? article.firstSeenAt}>{articleDate(article)}</time></div>
}

function Headline({ article }: { article: Article }) {
  return <a href={httpsLink(article.url)} target="_blank" rel="noreferrer" title={article.title !== displayTitle(article) ? article.title : undefined}>{displayTitle(article)}</a>
}

function StoryFacts({ article }: { article: Article }) {
  const brands = articleBrands(article).map(id => brandsById.get(id)?.name).filter(Boolean)
  return <>
    {article.summaryZh && <p className="article-summary">{article.summaryZh}</p>}
    {(article.eventDate || article.regions?.length || article.ingest === 'editorial' || brands.length > 1) && <div className="editorial-byline story-facts">
      {brands.length > 1 && <span>{brands.join(' × ')}</span>}
      {article.eventDate && <span>日期 {dateLabel(article.eventDate)}</span>}
      {article.regions?.length ? <span>{article.regions.join(' · ')}</span> : null}
      {article.ingest === 'editorial' && <span>人工核实</span>}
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

export function EditorialHome({ articles, following, saved, onSave, view, setView, followAction }: Props) {
  const [followingOnly, setFollowingOnly] = useState(false)
  const [category, setCategory] = useState('')
  const [focusIndex, setFocusIndex] = useState(0)
  const today = todayInShanghai()
  const followed = new Set(following)
  const personal = articles.filter(article => articleBrands(article).some(id => followed.has(id)))
  const consumerOnly = articles.filter(article => article.priority !== 'archive')
  const edition = followingOnly ? personal : consumerOnly
  const visible = edition.filter(article => !category || article.category === category)
    .sort((a, b) => dateKey(b).localeCompare(dateKey(a)) || b.firstSeenAt.localeCompare(a.firstSeenAt))
  const todayArticles = visible.filter(article => dateKey(article) === today)
    .sort((a, b) => rank(a.category) - rank(b.category))
  const todayIds = new Set(todayArticles.map(article => article.id))
  const focusStories = [...todayArticles, ...visible.filter(article => !todayIds.has(article.id))].slice(0, 5)
  const index = Math.min(focusIndex, Math.max(0, focusStories.length - 1))
  const lead = focusStories[index]
  const initialLead = focusStories[0]
  const changeScope = (next: boolean) => { setFollowingOnly(next); setFocusIndex(0) }
  const changeCategory = (next: string) => { setCategory(next); setFocusIndex(0) }
  const highlights = edition.filter(article => article.category === 'collab' && article.id !== initialLead?.id).slice(0, 3)
  const releases = edition.filter(article => (article.category === 'launch' || article.category === 'limited') && article.id !== initialLead?.id).slice(0, 3)
  const local = edition.filter(article => article.category === 'event' && article.city && article.id !== initialLead?.id).slice(0, 3)
  const upcoming = edition.filter(article => article.eventDate && article.eventDate >= today)
    .sort((a, b) => a.eventDate!.localeCompare(b.eventDate!)).slice(0, 3)
  const recentBrands = [...new Set(personal.flatMap(articleBrands).filter(id => followed.has(id)))].slice(0, 4)
  const archive = '#news?' + new URLSearchParams({ ...(followingOnly ? { following: '1' } : {}), ...(category ? { category } : {}) })
  const stream = (view === 'magazine' ? visible.filter(article => article.id !== initialLead?.id) : visible).slice(0, 14)

  return <div className="editorial">
    <div className="editorial-masthead">
      <div><p>BRAND RADAR<span />{dateLabel(today)}</p><h1>品牌动态</h1></div>
      <div className="layout-picker" role="group" aria-label="资讯视图">
        <Button variant="ghost" aria-pressed={view === 'magazine'} onClick={() => setView('magazine')}><LayoutGrid size={15} /> 杂志</Button>
        <Button variant="ghost" aria-pressed={view === 'compact'} onClick={() => setView('compact')}><List size={16} /> 列表</Button>
      </div>
    </div>
    <div className="editorial-toolbar">
      <div className="edition-picker" role="group" aria-label="首页资讯范围">
        <button aria-pressed={!followingOnly} onClick={() => changeScope(false)}>全部资讯</button>
        <button aria-pressed={followingOnly} onClick={() => changeScope(true)}>我的关注</button>
      </div>
      <div className="edition-categories" role="group" aria-label="资讯分类">
        {[{ id: '', label: '所有分类' }, ...types].map(item => <button key={item.id} aria-pressed={category === item.id} onClick={() => changeCategory(item.id)}>{item.label}</button>)}
      </div>
    </div>
    <div className={`newsdesk ${view}`}>
      {view === 'magazine' && lead && <section className="desk-feature" aria-label="重点资讯">
        <div className="desk-heading">
          <h2>{todayArticles.some(article => article.category === "collab" || article.category === "launch") ? "今日联名与发售" : "重点资讯"}</h2>
          {focusStories.length > 1 && <div className="desk-pagination" role="group" aria-label="重点资讯翻页">
            <Button variant="ghost" size="icon" aria-label="上一条重点" disabled={index === 0} onClick={() => setFocusIndex(index - 1)}><ChevronLeft size={16} /></Button>
            <span aria-live="polite" aria-atomic="true">{index + 1} / {focusStories.length}</span>
            <Button variant="ghost" size="icon" aria-label="下一条重点" disabled={index === focusStories.length - 1} onClick={() => setFocusIndex(index + 1)}><ChevronRight size={16} /></Button>
          </div>}
        </div>
        <article className={lead.imageUrl ? 'lead-story with-image' : 'lead-story'}>
          {lead.imageUrl && lead.imageLicense && httpsLink(lead.imageUrl) && <img src={lead.imageUrl} alt={lead.imageAlt ?? ''} />}
          <div className="lead-copy" aria-live="polite">
            <div className="lead-label"><span />{todayIds.has(lead.id) ? '今日重点' : '焦点'} · {typeLabel(lead.category)}<Save article={lead} saved={saved} onSave={onSave} /></div>
            <h3><Headline article={lead} /></h3>
            <Source article={lead} />
            <StoryFacts article={lead} />
            {lead.references && lead.references.length > 1 && <div className="article-references">{lead.references.slice(0, 3).map(ref => <a href={httpsLink(ref.url)} target="_blank" rel="noreferrer" key={ref.url}>{ref.name} <ArrowUpRight size={12} /></a>)}</div>}
            <a className="lead-original" href={httpsLink(lead.url)} target="_blank" rel="noreferrer">阅读原文 <ArrowUpRight size={15} /></a>
          </div>
        </article>
        {highlights.length > 0 && <div className="desk-roundup"><DeskHeading title="热门联名" href="#news?category=collab" label="更多" />
          {highlights.map(article => <article key={article.id}><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
        {!highlights.length && releases.length > 0 && <div className="desk-roundup"><DeskHeading title="新品与周边" href="#news?category=launch" label="更多" />
          {releases.map(article => <article key={article.id}><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
        {local.length > 0 && <div className="desk-roundup"><DeskHeading title="上海 · 北京" href="#news?category=event&local=1" label="更多" />
          {local.map(article => <article key={article.id}><p className="city-label"><MapPin size={13} />{article.city}</p><h3><Headline article={article} /></h3><Source article={article} /></article>)}
        </div>}
      </section>}
      <section className="latest desk-stream">
        <DeskHeading title="最新资讯" href={archive} label="资讯归档" />
        {stream.length ? <div className="desk-articles">{stream.map(article => <article className="article-row" key={article.id}>
          <div>
            <div className="desk-kicker"><b>{typeLabel(article.category)}</b><span>{articleBrands(article).map(id => brandsById.get(id)?.name).filter(Boolean).join(' · ')}</span></div>
            <h3><Headline article={article} /></h3><Source article={article} /><StoryFacts article={article} />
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
            {recentBrands.length > 0 && <div className="follow-tags">{recentBrands.map(id => <a href={`#news?brand=${encodeURIComponent(id)}`} key={id}>{brandsById.get(id)?.name ?? id}</a>)}</div>}
            {followAction}
          </div>
        </section>
        <section>
          <DeskHeading title="即将发售" href="#calendar" label="日历" />
          {upcoming.length > 0 ? <ul className="desk-dates">{upcoming.map(article => <li key={article.id}><time dateTime={article.eventDate!}>{article.eventDate!.slice(5).replace('-', '/')}</time><Headline article={article} /></li>)}</ul> :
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
