import { expect, test } from '@playwright/test'

test('verified collaboration appears once for both brands and links to both publishers', async ({ page }) => {
  test.skip(process.env.VERIFY_EDITORIAL_CASE !== '1', 'Requires the real collected editorial snapshot')
  await page.clock.setFixedTime(new Date('2026-12-09T20:00:00+08:00'))
  await page.goto('./')
  await expect(page.locator('.lead-story')).toContainText('M Stand × Barbour')
  await expect(page.locator('.lead-story')).toContainText('人工核实')
  await expect(page.locator('.lead-story').getByRole('link', { name: 'SocialBeta' })).toHaveAttribute('href', 'https://socialbeta.com/campaign/29194')
  await expect(page.locator('.lead-story').getByRole('link', { name: '品牌星球精选' })).toHaveAttribute('href', 'https://www.brandstar.com.cn/select/11078/')
  for (const brand of ['coffee-01', 'partner-barbour']) {
    await page.goto('./#news?brand=' + brand)
    const card = page.locator('.article-list article').filter({ hasText: 'M Stand × Barbour' })
    await expect(card).toHaveCount(1)
    await expect(card).toContainText('2026/12/09')
    await expect(card).toContainText('中国大陆')
  }
  await page.goto('./#brands?q=Barbour')
  await expect(page.locator('.brand-card')).toContainText('暂无可用数据源')
})
