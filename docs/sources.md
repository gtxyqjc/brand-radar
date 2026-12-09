# 数据源清单与核验

品牌选择完整保留在 `config/brand-radar-selected.json`。已配置来源见 `config/sources.json`，待核验地址见 `config/source-candidates.json`。后者不进入生产采集。带入口的条目仅跳转已经核实的网站。

在 GitHub Actions 的 **Audit candidate sources → Run workflow** 中可手动核验。标准 GitHub runner 会先查 robots，再报告 HTTP 状态、内容类型、RSS/Atom 条数或候选 HTML 链接数，以及访问和解析失败原因。报告可用于人工比对网站订阅声明与条款，不能代替授权评估。诊断独立运行，不改数据、不部署。Code Cloud 出口 403 仅说明开发环境访问受限。

## 2026-12-09 回填验证

5 个端点全部成功，共 4 家发布方、2 个匹配品牌。22 条去重后的资讯中，11 条具有可验证的近 30 天发布时间，另外 11 条没有提供发布时间，只记录发现时间。前一版的 8 条包含在总数内，新增 14 条。来源覆盖仍以科技为主，此次没有可录入日历的活动日期。 [来源核验](https://github.com/gtxyqjc/brand-radar/actions/runs/48290661221) · [采集验证](https://github.com/gtxyqjc/brand-radar/actions/runs/48291130046) · [真实数据快照](https://github.com/gtxyqjc/brand-radar/blob/v2-backfill-review/public/data/snapshot.json)

| 端点 | 类型 | 去重后留存 |
| --- | --- | ---: |
| Apple 中国大陆新闻室 | 官方 Atom | 8 |
| Apple 全球新闻室 | 官方 Atom | 3 |
| IT之家 | 中国大陆媒体 RSS | 1 |
| 9to5Mac | 垂直媒体 RSS | 6 |
| Gematsu | 垂直媒体 RSS | 4 |

这些站点主动发布公共订阅端点，诊断确认可读取且 robots 未阻止相应地址。项目以低频索引方式仅保存标题、原文链接、来源、匹配品牌和时间元数据。不会转载正文或图片。Apple 跨地区新闻室按原文路径去重，中国大陆版首先入库。媒体按所配置品牌名、别名与标题事件关键词筛选，摘要只在内存中辅助品牌匹配。媒体报道里的预测或传闻保留来源标签，不转换为已确认的发售日期。

运行 `python3 scripts/collect.py --backfill-days 30` 可回填公开订阅窗口，以及来源明确审核过的可选 `archiveUrls`。仅含更新时间的文章不计入 30 天已知发布时间统计。当前来源的公开订阅窗口不保证覆盖近 30 天的每一篇文章。生产工作流可手动打开 **backfill** 输入。失败源保留历史条目。HTML 解析只接受已审核路径上的结构化文章及公开公告链接，已用测试用例验证，暂无审核通过的 HTML 端点上线。

| 未启用项 | 核验结论 |
| --- | --- |
| LEGO | 两个新闻候选地址返回 404，保留已核验的公司官网入口。 |
| Sony 品牌新闻及 Starbucks | Sony robots 返回 403，星巴克中国 robots 超时，另一候选域返回 403。PlayStation 博客条款限制自动访问，保留官方入口。 |
| Nike、DJI | 新闻室可访问，但当前页面没有稳定的静态公告链接或中国区采集条件未确认。DJI GitHub 开发 SDK feed 可读，超出消费资讯范围。 |
| Hypebeast、Highsnobiety、少数派 | RSS 可解析，条款对自动访问／抓取有限制，仅提供链接。 |
| PR Newswire | 公开 RSS 可解析，当前条款限制自动索引和转发，未找到适用于本项目的例外。 |
| MacStories、The Verge | RSS 或 Atom 可读，条款对数据分析或二次使用有附加限制，保留媒体入口。 |
| MacRumors、Notebookcheck | 前者重定向到尚未核验的主机，后者返回 XML 而非公告页；未完成对应格式和许可确认。 |
