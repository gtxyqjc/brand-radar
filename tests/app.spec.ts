import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

const { brands: configuredBrands } = JSON.parse(readFileSync(new URL('../config/brand-radar-selected.json', import.meta.url), 'utf8'))

const partners = JSON.parse(readFileSync(new URL('../config/partner-brands.json', import.meta.url), 'utf8'))
const brands = [...configuredBrands, ...partners]

test('production build renders at project path and brand preferences survive refresh', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('./')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByRole('heading', { name: '最近更新' })).toBeVisible()
  const response = await page.request.get('data/snapshot.json')
  expect(response.ok()).toBeTruthy()
  const snapshot = await response.json()
  expect(snapshot.schemaVersion).toBe(1)
  await expect(page.locator('.desk-follow')).toContainText(`已关注 ${brands.length} 个品牌`)
  if (!snapshot.articles.length) {
    await expect(page.getByText(/暂无匹配资讯/)).toBeVisible()
  } else {
    await expect(page.locator('.lead-story h3')).toBeVisible()
  }
  await page.getByRole('button', { name: '打开全局搜索' }).click()
  await page.getByRole('textbox', { name: '搜索品牌与资讯' }).fill('MStand')
  await page.getByRole('dialog').locator('a[href^="#brands"]').getByText('M Stand', { exact: false }).first().click()
  // Wait for the hash route to finish rendering before matching the brand. The
  // previous page can contain several headlines referring to the same brand.
  await expect(page).toHaveURL(/#brands\?q=/)
  await expect(page.locator('.brand-card').getByRole('heading', { name: 'M Stand', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '取消关注 M Stand', exact: true }).click()
  await page.reload()
  await expect(page.getByRole('button', { name: '关注 M Stand', exact: true })).toHaveAttribute('aria-pressed', 'false')
  await page.goto('./#brands')
  await expect(page.locator('.brand-card')).toHaveCount(brands.length)
  await page.getByRole('button', { name: '只看关注' }).click()
  await expect(page.locator('.brand-card')).toHaveCount(brands.length - 1)
  await page.getByRole('button', { name: /一键关注全部/ }).click()
  await expect(page.locator('.brand-card')).toHaveCount(brands.length)
  await page.getByRole('button', { name: '切换深色模式' }).click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(errors).toEqual([])
})

test('mobile calendar and source status stay within viewport; failed data can be retried', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let fail = true
  await page.route('**/data/snapshot.json', route => fail ? route.fulfill({ status: 503 }) : route.continue())
  await page.goto('./')
  await expect(page.getByRole('alert')).toContainText('资讯暂时无法载入')
  fail = false
  await page.getByRole('button', { name: '重试' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: '最近更新' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  await page.getByRole('navigation').getByRole('link', { name: '日历', exact: true }).click()
  const month = page.locator('.month strong')
  const previous = await month.innerText()
  await page.getByRole('button', { name: '下个月' }).click()
  await expect(month).not.toHaveText(previous)
  await page.getByRole('link', { name: '信息源与采集状态' }).click()
  await page.getByRole('combobox', { name: '核验状态' }).selectOption('unavailable')
  await expect(page.locator('.source-table article, .empty')).not.toHaveCount(0)
  await expect(page.locator('.source-table a').first()).toHaveAttribute('href', /^https:\/\//)
  await expect(page.locator('.source-table .verified_auto')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})

test('isolated article fixture supports filters, unknown dates and saved archive', async ({ page }) => {
  const now = new Date().toISOString()
  const shanghaiToday = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
  await page.route('**/data/snapshot.json', route => route.fulfill({ json: {
    schemaVersion: 1,
    lastSuccessfulCheckAt: now,
    checks: {},
    articles: [{
      id: 'fixture-1', brandId: 'tech-01', sourceId: 'fixture', sourceName: '仅测试 · 虚拟来源',
      title: '测试样本联名', url: 'https://example.invalid/fixture', category: 'collab',
      publishedAt: null, firstSeenAt: now, eventDate: shanghaiToday,
    }],
  } }))
  await page.addInitScript(() => {
    if (localStorage.getItem('brand-radar.following') === null) {
      localStorage.setItem('brand-radar.following', JSON.stringify(['coffee-01']))
    }
  })
  await page.goto('./')
  await page.getByRole('button', { name: '列表', exact: true }).click()
  const feed = page.locator('.latest')
  const fixture = feed.getByRole('link', { name: '测试样本联名', exact: true })
  await expect(page.locator('.desk-follow').getByText(/已关注 1 个品牌/)).toBeVisible()
  await expect(fixture).toBeVisible()
  await page.getByRole('button', { name: '我的关注', exact: true }).click()
  await expect(fixture).toHaveCount(0)
  await page.getByRole('button', { name: /一键关注全部/ }).click()
  await expect(fixture).toBeVisible()
  await page.reload()
  await expect(page.getByRole('button', { name: '列表', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await expect(fixture).toBeVisible()
  await page.goto('./#news')
  await expect(page.getByText('发布 未知')).toBeVisible()
  await expect(page.getByRole('link', { name: '测试样本联名' })).toHaveAttribute('href', 'https://example.invalid/fixture')
  await page.getByRole('combobox', { name: '发布时间筛选' }).selectOption('7')
  await expect(page.getByText('暂无匹配资讯')).toBeVisible()
  await page.getByRole('combobox', { name: '发布时间筛选' }).selectOption('')
  await page.getByRole('button', { name: '新品发售' }).click()
  await expect(page.getByText('暂无匹配资讯')).toBeVisible()
  await page.getByRole('button', { name: '联名合作' }).click()
  await page.getByRole('button', { name: '收藏资讯' }).click()
  await page.getByRole('link', { name: '我的收藏' }).click()
  await page.reload()
  await expect(page.getByRole('button', { name: '取消收藏' })).toBeVisible()
  await page.goto('./#calendar')
  await page.getByRole('button', { name: shanghaiToday + ' 有活动' }).click()
  await expect(page.getByRole('link', { name: /测试样本联名/ })).toBeVisible()
})
