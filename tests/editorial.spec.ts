import { expect, test } from '@playwright/test'
import { denseSnapshot } from './editorial-fixture.mjs'

for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  test(`editorial layout fits ${viewport.width} and keeps dated activities honest`, async ({ page }) => {
    await page.setViewportSize(viewport)
    await page.route('**/data/snapshot.json', route => route.fulfill({ json: denseSnapshot() }))
    await page.goto('./')
    await expect(page.locator('.lead-story h3')).toBeVisible()
    await expect(page.locator('.latest .desk-articles article')).toHaveCount(14)
    await expect(page.locator('.editorial-byline').getByText('媒体报道').first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(viewport.width)
    const lead = await page.locator('.lead-story').boundingBox()
    const first = await page.locator('.latest .desk-articles article').first().boundingBox()
    expect(lead?.y).toBeLessThan(viewport.height / 2)
    expect(first?.y).toBeLessThan(viewport.height)
    await expect(page.locator('.desk-dates li')).toHaveCount(1)
    const pagination = page.getByRole('group', { name: '重点资讯翻页' })
    const previous = pagination.getByRole('button', { name: '上一条重点' })
    const next = pagination.getByRole('button', { name: '下一条重点' })
    const latestFirst = await page.locator('.latest .article-row h3').first().innerText()
    const firstHeadline = await page.locator('.lead-story h3').innerText()
    await expect(previous).toBeDisabled()
    await expect(pagination).toContainText('1 / 5')
    await next.click()
    await expect(page.locator('.lead-story h3')).not.toHaveText(firstHeadline)
    await expect(page.locator('.latest .article-row h3').first()).toHaveText(latestFirst)
    for (let remaining = 0; remaining < 3; remaining++) await next.click()
    await expect(next).toBeDisabled()
    await expect(pagination).toContainText('5 / 5')
    await page.getByRole('group', { name: '资讯分类' }).getByRole('button', { name: '新品发售' }).click()
    await expect(pagination).toContainText('1 / 5')
    await page.getByRole('group', { name: '资讯分类' }).getByRole('button', { name: '所有分类' }).click()
    await page.getByRole('button', { name: '列表', exact: true }).click()
    await expect(page.locator('.lead-story')).toHaveCount(0)
    await expect(page.locator('.latest .desk-articles article')).toHaveCount(14)
    await page.getByRole('group', { name: '资讯分类' }).getByRole('button', { name: '限定周边' }).click()
    expect(await page.locator('.latest .desk-articles article').count()).toBeGreaterThan(0)
    await expect(page.locator('.latest .desk-kicker b').first()).toHaveText('限定周边')
  })
}

test('preferences are retained, filters intersect and brand concentration is limited', async ({ page }) => {
  const snapshot = denseSnapshot()
  const first = snapshot.articles[0]
  snapshot.articles = [
    ...Array.from({ length: 7 }, (_, n) => ({ ...first, id: 'repeat-' + n, industryIds: ['fashion'], newsTypes: ['collab'], regions: ['中国大陆'] })),
    ...snapshot.articles,
  ]
  await page.route('**/data/snapshot.json', route => route.fulfill({ json: snapshot }))
  await page.goto('./')
  const stream = page.locator('.latest .article-row')
  await expect(stream.first()).toBeVisible()
  const firstIds = await stream.evaluateAll(rows => rows.map(row => row.getAttribute('data-article-id')))
  expect(firstIds.filter(id => id?.startsWith('repeat-')).length).toBeLessThanOrEqual(3)
  expect(firstIds.join(',')).not.toMatch(/repeat-\d,repeat-\d,repeat-\d/)
  await page.getByRole('button', { name: '潮流服饰', exact: true }).click()
  await page.getByLabel('地区筛选').selectOption('domestic')
  await expect(stream.first()).toBeVisible()
  await expect(stream).toHaveCount(2)
  await page.getByText('推荐设置', { exact: true }).click()
  await page.getByRole('checkbox', { name: '品牌联名', exact: true }).uncheck()
  await expect(stream).toHaveCount(0)
  await page.reload()
  await page.getByText('推荐设置', { exact: true }).click()
  await expect(page.getByRole('checkbox', { name: '品牌联名', exact: true })).not.toBeChecked()
})
