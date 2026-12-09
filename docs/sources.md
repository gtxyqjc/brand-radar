# 数据源清单与核验

原始选择见 config/brand-radar-selected.json，211 个候选渠道均待核验。config/sources.json 记录具体渠道的核验结论，brandId 对应原始品牌；保留附件中所有品牌和候选。

| 状态 | 录入原则 |
| --- | --- |
| verified_auto | 官方归属、无需登录、内容格式、自动访问许可和抽样均已核验。字段包含 URL、域名与核验依据。 |
| verified_link | 已确认官方归属，网站提供官方外链。 |
| unavailable | 当前无法检查访问，暂停自动采集并保留历史。 |
| unverified | 尚未确认，不公开候选 URL，不发出自动请求。 |

采用 GitHub Actions 标准 runner 核验生产连接。Apple 中国大陆和全球新闻室均在官网明确公开 Atom 订阅地址，两个地址及 robots.txt 在 runner 可达。中国大陆版用于索引官方原文的标题、链接与时间元数据，保留原文出处，不复制正文、图片或附件。Atom 的 updated 表示更新时间，不作为发布时间。全球站作为官方入口，避免在目前按 URL 去重的情况下重复展示两种语言版本。

PlayStation 官方博客可访问，但其[网站条款](https://www.playstation.com/en-us/legal/website-terms-of-use/)限制自动访问与转载，只提供官方入口。LEGO 候选公告地址在 runner 返回 404，暂不采集。进一步覆盖以核验记录为准。

使用品牌官网导航确认 feed 归属，查阅使用条款并检查 robots.txt，记录核验日期、采集范围、证据及市场。以小流量发出 GET 后抽样检查原文链接及时间字段，遇到登录、验证码、限流或禁止采集时结束本次操作。微信公众号、小红书等受限渠道可在确认官方身份后作为入口。无图片授权时只发布信息元数据与原创视觉。
