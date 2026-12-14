import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import { denseSnapshot } from './editorial-fixture.mjs'

const [before, after, output = '/tmp/brand-radar-visual'] = process.argv.slice(2)
if (!before || !after) throw new Error('Pass the before URL and the after URL')
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE || undefined })
const snapshot = denseSnapshot()

try {
  for (const [variant, url, fixture] of [['before', before, true], ['after', after, true], ['after-real', after, false]]) {
    for (const [device, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]]) {
      const page = await browser.newPage({ viewport: { width, height }, colorScheme: 'light' })
      if (fixture) {
        await page.route('**/data/snapshot.json', route => route.fulfill({ json: snapshot }))
      }
      await page.goto(url)
      await page.getByRole('heading', { name: /最近更新|最新资讯/, exact: true }).waitFor()
      await page.locator('.latest .article-row').first().waitFor()
      await page.evaluate(async testEdition => {
        await document.fonts.ready
        if (testEdition) {
          const note = document.createElement('span')
          note.textContent = '布局测试 · 合成数据'
          note.style.cssText = 'position:fixed;right:8px;bottom:8px;z-index:10;background:#252019;color:white;padding:4px 7px;font:11px sans-serif'
          document.body.append(note)
        }
      }, fixture)
      if (await page.evaluate(() => document.documentElement.scrollWidth) !== width) throw new Error(`${variant} ${device} overflow`)
      await page.screenshot({ path: `${output}/${variant}-${device}.png`, animations: 'disabled' })
      await page.close()
    }
  }
} finally {
  await browser.close()
}
