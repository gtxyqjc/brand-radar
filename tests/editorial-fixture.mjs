const samples = [
  ['sports-01', 'collab', 'Nike 联名系列揭晓：从跑道档案重新理解日常运动'],
  ['tech-01', 'launch', 'Apple 发布春季新品，焦点回到轻量与日常创作'],
  ['coffee-01', 'limited', 'M Stand 推出城市限定杯具，首批主题围绕街区生活'],
  ['toys-04', 'event', 'LEGO 上海线下展览公布新一期开放安排'],
  ['coffee-02', 'launch', '星巴克发布季节菜单，回归经典风味与新鲜搭配'],
  ['sports-02', 'collab', 'adidas 公布联名新作，档案鞋型换上全新面料'],
  ['tech-06', 'launch', 'Sony 新品预告聚焦小尺寸硬件与轻量创作场景'],
  ['tech-08', 'event', 'DJI 北京见面会开放报名，活动将展示户外拍摄方案'],
  ['toys-01', 'limited', '泡泡玛特公布限定周边与主题展陈细节'],
  ['fashion-01', 'collab', '优衣库联名系列加入轻薄设计与跨季度搭配'],
  ['coffee-03', 'launch', '瑞幸咖啡推出春季新品并公布首轮活动安排'],
  ['ip-01', 'limited', '三丽鸥发布限定周边，复古配色回归'],
]

export function denseSnapshot() {
  const now = new Date()
  const future = new Date(now.getTime() + 4 * 86400_000).toISOString().slice(0, 10)
  return {
    schemaVersion: 1,
    lastSuccessfulCheckAt: now.toISOString(),
    checks: {},
    articles: Array.from({ length: 36 }, (_, index) => {
      const [brandId, category, title] = samples[index % samples.length]
      const published = new Date(now.getTime() - index * 1800_000).toISOString()
      return {
        id: 'layout-fixture-' + index, brandId, category,
        title: index < samples.length ? title : `${title} · 测试样本 ${index + 1}`,
        sourceId: 'layout-fixture',
        sourceName: index % 2 ? '测试媒体' : '测试品牌',
        sourceKind: index % 2 ? 'media' : 'official',
        url: 'https://example.invalid/editorial-test/' + index,
        publishedAt: published, firstSeenAt: published,
        eventDate: index === 3 ? future : null,
        ...(index === 3 ? { city: '上海' } : index === 7 ? { city: '北京' } : {}),
      }
    }),
  }
}
