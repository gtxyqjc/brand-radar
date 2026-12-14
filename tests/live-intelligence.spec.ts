import { expect, test } from '@playwright/test'

test('verified collaboration appears once for both brands and links to both publishers', async ({ page }) => {
  test.skip(process.env.VERIFY_EDITORIAL_CASE !== '1', 'Requires the real collected editorial snapshot')
  await page.clock.setFixedTime(new Date('2026-12-09T20:00:00+08:00'))
  await page.goto('./')
  await page.getByLabel('品牌筛选').selectOption('partner-barbour')
  await expect(page.locator('.lead-story')).toContainText('M Stand × Barbour')
  await expect(page.locator('.lead-story')).toContainText('人工核实')
  await expect(page.locator('.lead-story').getByRole('link', { name: 'SocialBeta' })).toHaveAttribute('href', 'https://socialbeta.com/campaign/29194')
  await expect(page.locator('.lead-story').getByRole('link', { name: /品牌星球精选/ })).toHaveAttribute('href', 'https://www.brandstar.com.cn/select/11078/')
  await page.locator('.lead-story').getByRole('link', { name: '活动详情' }).click()
  await expect(page.getByRole('heading', { name: '活动时间线' })).toBeVisible()
  await expect(page.getByText('发行数量', { exact: true }).locator('..')).toContainText('未知')
  await expect(page.getByText('斗篷搭配三次券包', { exact: false })).toBeVisible()
  for (const brand of ['coffee-01', 'partner-barbour']) {
    await page.goto('./#news?brand=' + brand)
    const card = page.locator('.article-list article').filter({ hasText: 'M Stand × Barbour' })
    await expect(card).toHaveCount(1)
    await expect(card).toContainText('2026/12/09')
    await expect(card).toContainText('中国大陆')
  }
  await page.goto('./#brands?q=Barbour')
  await expect(page.locator('.brand-card')).toContainText(/部分覆盖|采集异常/)
})

test('the release snapshot separates official dates from unconfirmed forecasts and measures recommendation mix', async ({ page }) => {
  test.skip(process.env.VERIFY_EDITORIAL_CASE !== '1', 'Requires the real collected editorial snapshot')
  await page.goto('./')
  await expect(page.locator('.lead-story')).toBeVisible()
  const ids = new Set(await page.locator('.desk-articles [data-article-id]').evaluateAll(nodes => nodes.map(node => node.getAttribute('data-article-id'))))
  const more = page.getByRole('button', { name: '下一条重点' })
  for (let i = 0; i < 5; i++) {
    ids.add(await page.locator('.lead-story').getAttribute('data-article-id'))
    if (!await more.count() || !await more.isEnabled()) break
    await more.click()
  }
  const response = await page.request.get('data/snapshot.json')
  const data = await response.json()
  const mix: Record<string, number> = {}
  for (const article of data.articles.filter((item: { id: string }) => ids.has(item.id))) {
    for (const tag of article.industryIds ?? []) mix[tag] = (mix[tag] ?? 0) + 1
  }
  console.log(`::notice title=Homepage recommendation sectors::${JSON.stringify({ count: ids.size, mix })}`)
  const preview = data.articles.find((item: { campaignId?: string }) => item.campaignId === 'luckin-genshin-winter-2026')
  expect(preview.eventDate).toBeNull()
  expect(preview.expectedOn).toBe('2026-12-14')
  await page.goto('./#campaign?id=' + preview.id)
  await expect(page.locator('.campaign-detail')).toContainText('第三方预告')
  await expect(page.locator('.campaign-detail')).toContainText('2026/12/21')
})
