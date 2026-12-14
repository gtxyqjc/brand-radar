"""Check public citations disclosed by the wiki without enabling recurring collection."""
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from article_metadata import story_metadata
from diagnose import read

CITATIONS = [
    ("蜜雪联名", "https://www.ganhuoku.cn/archives/371046", r"月|联名|周边|上线|发售|开售"),
    ("茶饮联名首轮预告", "https://www.ganhuoku.cn/archives/370547", r"月|周边|发售|开售"),
    ("喜茶与泡泡玛特", "https://www.ganhuoku.cn/archives/371151", r"月|周边|上线|联名|发售|开售"),
    ("王者荣耀手办", "https://www.ganhuoku.cn/archives/371048", r"月|周边|发售|上线|开售"),
    ("M Stand 交叉核对", "https://www.ganhuoku.cn/archives/371135", r"月|斗篷|周边|发售|开售"),
    ("海绵宝宝行业媒体", "https://www.ganhuoku.cn/archives/370831", r"瑞幸|海绵宝宝|海盐坚果|第二弹"),
    ("原神官方视频", "https://www.bilibili.com/ja/video/BV1bLkWzBExi/", r"瑞幸|Luckin|BV1bLkWzBExi"),
    ("原神媒体报道", "https://gamesandchill.com/en/news/genshin-impact-luckin-coffee-collaboration-starts-december-14/", r"December 14|Dec\. 14|December 21|Luckin Coffee"),
    ("以闪亮之名官方帖", "https://www.taptap.cn/moment/875080021373354085", r"爷爷不泡茶|以闪亮之名|闪亮由我"),
    ("新浪报道", "https://finance.sina.com.cn/jjxw/2026-12-06/doc-inkcerym7630592.shtml", r"爷爷不泡茶|以闪亮之名|百联"),
]
for name, url, pattern in CITATIONS:
    host = urlsplit(url).hostname
    try:
        try:
            _, _, _, policy = read(f"https://{host}/robots.txt", {host})
        except HTTPError as error:
            if error.code not in (404, 410):
                raise
            policy = ""
        robots = RobotFileParser()
        robots.parse(policy.splitlines())
        if not robots.can_fetch("BrandRadar", url):
            print(f"::notice title={name}::robots 排除 {url}")
            continue
        status, mime, address, html = read(url, {host})
        title, published, body = story_metadata(html)
        text = [line[:240] for line in body.splitlines() if re.search(pattern, line, re.I)][:6]
        print(f"::notice title={name}::{status} {mime} {address}; {title}; {published}; {text}")
    except (OSError, ValueError) as error:
        print(f"::notice title={name}::{type(error).__name__}: {error}")
    time.sleep(1)
