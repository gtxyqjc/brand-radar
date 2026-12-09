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
    await page.getByRole('button', { name: '列表', exact: true }).click()
    await expect(page.locator('.lead-story')).toHaveCount(0)
    await expect(page.locator('.latest .desk-articles article')).toHaveCount(14)
    await page.getByRole('group', { name: '资讯分类' }).getByRole('button', { name: '限定周边' }).click()
    expect(await page.locator('.latest .desk-articles article').count()).toBeGreaterThan(0)
    await expect(page.locator('.latest .desk-kicker b').first()).toHaveText('限定周边')
  })
}
