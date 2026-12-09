# Brand Radar · 品牌雷达

发现关注品牌的联名、新品、限定周边、快闪和线下活动。查看原始出处、品牌索引、发售日历和历史资讯。新用户默认关注导入的全部已选品牌，已有关注保留，可一键补齐。首页支持在「我的关注」和「全部资讯」之间切换。收藏、关注和主题保存在当前浏览器。

使用 React 19、TypeScript、Vite、Tailwind CSS、shadcn/ui 按钮模式、Lucide 和 Fuse.js。Python 标准库处理公开 RSS、Atom 和经过核验的 HTML 公告页，历史记录保存在静态 JSON。封面是原创站点插图，文章指向经过验证的官方原文。项目使用公开 GitHub 仓库、标准免费 Actions runner 和 GitHub Pages。

## 本地启动

需要 Node.js 22+、npm 和 Python 3.11+。

```sh
npm ci
npm run dev
```

## 验证

```sh
npm test
npm run build
npx playwright install chromium
npm run test:e2e
python3 scripts/collect.py --dry-run
```

已有 Chromium 时，可使用 `BROWSER_EXECUTABLE=/path/to/chromium npm run test:e2e`。浏览器测试以生产构建和实际项目路径运行。测试样本不会进入 Pages 产物。

## 品牌与采集

`config/brand-radar-selected.json` 保存全部用户选定品牌与候选渠道，`config/sources.json` 保存具体核验记录。仅有带日期和依据的 `verified_auto` 源才允许采集。首批自动采集 Apple 中国大陆及全球新闻室、IT之家、9to5Mac、Gematsu。其他渠道按核验结果标记为仅提供入口、暂不可访问或待核验。首页默认展示全部资讯，可切换关注和杂志／列表视图；来源覆盖及检查记录在信息源页。

采集只访问配置中的 HTTPS 域名，限制响应体、请求间隔、超时和重试。按去除已知跟踪参数后的原文 URL 去重，保留首次发现时间与历史数据。对没有可信发布时间的条目显示「未知」。日历只使用单独核验的 `eventDate`（`YYYY-MM-DD`，上海时区）；RSS 模块不会从非结构化文案推断活动日期。失败的来源保留上次成功数据并单独记录失败。

## GitHub Pages

1. 使用公开 GitHub 仓库并在 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**。
2. 将项目提交进入 `main`。生产工作流在该分支推送、每小时第 17 分钟和手动运行时采集、测试并部署。定时调度由 GitHub 管理，可能延迟。
3. 首次上线或补录时，可手动运行生产工作流并勾选 **backfill**；独立的 **Audit candidate sources** 工作流提供候选网络及解析诊断。定时任务在生产 workflow 内构建、保存快照、上传 Pages artifact 和部署，并核对公开 JSON 的 SHA-256。使用 `GITHUB_TOKEN` 持久化数据时无需也不会依赖触发另一条工作流。该流程需要允许工作流写入快照；若分支保护限制写入，应维护合适的快照持久化流程。
4. 站点使用相对资源路径和 hash 路由，无需服务端重写。生产工作流只在公开仓库和 `main` 上启动。

[产品需求与计划](docs/product.md) · [数据源清单](docs/sources.md) · [测试方案](docs/testing.md)
