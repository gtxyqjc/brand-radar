import { ArrowUpRight } from 'lucide-react'
import { sources, articleBrands, brandsById, dateLabel, displayTitle, httpsLink, publication, type Article } from './data'
import { industries, itemIndustries, itemTypes, newsTypes, todayInShanghai } from './recommendations'

export function CampaignDetail({ article }: { article: Article }) {
  const refs = article.references?.length ? article.references : [{ sourceId: article.sourceId, name: article.sourceName, title: article.title, url: article.url }]
  const today = todayInShanghai()
  const publishers = new Set(refs.map(ref => new URL(ref.url).hostname.replace(/^www\./, '')))
  const confirmed = refs.some(ref => sources.find(source => source.id === ref.sourceId)?.kind === 'official')
  const confidence = confirmed ? '含品牌或 IP 官方公告' : article.expectedOn && !article.eventDate
    ? '第三方预告，尚待核实' : publishers.size > 1 ? '多站报道，未核实官方公告' : '单站媒体报道'
  const attribution = article.ingest === 'automatic' ? (article.reviewedAt ? '自动发现 · 人工补充核验' : '自动发现') : '人工收录'
  const status = article.endDate && article.endDate < today ? '已结束' :
    article.eventDate && article.eventDate > today ? '即将开始' : article.eventDate === today ? (confirmed ? '今天发售或开始' : '媒体报道今日发售或开始') :
    article.eventDate && article.endDate ? '进行中' : article.eventDate ? '发售日已过，结束时间未知' : article.expectedOn ? '第三方预告待核实' : '活动时间未知'
  const values = [
    ['活动状态', status], ['报道日期', dateLabel(publication(article))], ['官宣日期', dateLabel(article.announcedOn)],
    ['发售或活动日期', dateLabel(article.eventDate)], ['媒体预告日期', dateLabel(article.expectedOn)], ['活动结束日期', dateLabel(article.endDate)],
    ['适用地区', article.regions?.join('、') || '未知'], ['周边款式', article.variants?.join('、') || '未知'],
    ['发行数量', article.quantity || '未知'], ['获取方式', article.acquisition || '未知'],
    ['最后检查', dateLabel(article.lastCheckedAt ?? article.reviewedAt)],
    ['信息依据', confidence], ['收录方式', attribution],
    ['交叉验证', refs.length > 1 ? `${publishers.size} 个站点 · ${refs.length} 篇资料` : '单一来源'],
  ]
  return <article className="campaign-detail">
    <div className="campaign-tags">
      {industries.filter(item => itemIndustries(article).includes(item.id)).map(item => <span key={item.id}>{item.label}</span>)}
      {newsTypes.filter(item => itemTypes(article).includes(item.id)).map(item => <span key={item.id}>{item.label}</span>)}
    </div>
    <h2>{displayTitle(article)}</h2>
    <div className="campaign-brands">{articleBrands(article).map(id => <a href={`#news?brand=${encodeURIComponent(id)}`} key={id}>{brandsById.get(id)?.name ?? id}</a>)}</div>
    {article.imageUrl && httpsLink(article.imageUrl) && article.imageLicense && httpsLink(article.imageLicense) && <figure>
      <img src={article.imageUrl} alt={article.imageAlt ?? ''} />
      <figcaption><a href={article.imageLicense} target="_blank" rel="noreferrer">图片许可 · {article.imageCredit ?? '授权说明'}</a></figcaption>
    </figure>}
    {article.summaryZh && <p>{article.summaryZh}</p>}
    <dl>{values.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
    {article.timeline?.length ? <section><h3>活动时间线</h3><ul>{article.timeline.map(phase =>
      <li key={phase.date + phase.title}><time dateTime={phase.date}>{dateLabel(phase.date)}</time> <a href={httpsLink(phase.url)} target="_blank" rel="noreferrer">{phase.title}</a></li>
    )}</ul></section> : null}
    <section><h3>原文与核验</h3>

      <ul>{refs.map(ref => <li key={ref.url}><a href={httpsLink(ref.url)} target="_blank" rel="noreferrer">{ref.name} · {ref.title} <ArrowUpRight size={13} /></a></li>)}</ul>
    </section>
  </article>
}
