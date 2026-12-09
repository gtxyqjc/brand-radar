"""Read bounded publisher listings and in-site RSS search to audit candidate cases."""
from html.parser import HTMLParser
import re
import time
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError

from collect import feed_entries
from diagnose import read

HOSTS = {"socialbeta.com", "radar.brandstar.com.cn", "www.brandstar.com.cn"}
CASES = {
    "M Stand × Barbour": (r"M\s*Stand", r"Barbour"),
    "瑞幸 × 海绵宝宝第二弹": (r"瑞幸|Luckin", r"海绵宝宝|SpongeBob"),
    "瑞幸 × 原神预告": (r"瑞幸|Luckin", r"原神|Genshin"),
    "瑞幸即享 × 面包超人": (r"瑞幸|Luckin", r"面包超人|Anpanman"),
    "蜜雪冰城 × 盗墓笔记预告": (r"蜜雪冰城|蜜雪|Mixue", r"盗墓笔记|Daomu|Lost Tomb"),
    "Shake Shack × 泡泡玛特 NYOTA": (r"Shake\s*Shack|昔客堡", r"泡泡玛特|NYOTA"),
    "爷爷不泡茶 × 以闪亮之名": (r"爷爷不泡茶|Grandpa", r"以闪亮之名|Life Makeover|Shining Nikki"),
}


class Links(HTMLParser):
    def __init__(self, origin):
        super().__init__()
        self.origin = origin
        self.href = ""
        self.title = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            props = dict(attrs)
            self.href = urljoin(self.origin, props.get("href", ""))
            self.title = [props.get("title") or ""]
        if tag == "img" and self.href:
            self.title.append(dict(attrs).get("alt") or "")

    def handle_data(self, body):
        if self.href:
            self.title.append(body.strip())

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            parts = urlsplit(self.href)
            if parts.hostname in HOSTS and re.fullmatch(r"/(?:select|campaign|article)/\d+/?", parts.path):
                self.rows.append((" ".join(filter(None, self.title)), self.href, ""))
            self.href = ""
            self.title = []


def audit():
    policies = {}
    feeds = []
    listings = []
    targets = [
        ("https://socialbeta.com/", "listing"),
        ("https://socialbeta.com/campaign", "listing"),
        ("https://radar.brandstar.com.cn/", "listing"),
        ("https://www.brandstar.com.cn/feed/", "feed"),
        ("https://www.brandstar.com.cn/feed/?post_type=brandstar_select", "feed"),
    ]
    queries = ["海绵宝宝", "原神", "面包超人", "盗墓笔记", "NYOTA", "以闪亮之名"]
    targets += [("https://www.brandstar.com.cn/feed/?" + urlencode({"s": word}), "search") for word in queries]
    for url, kind in targets:
        host = urlsplit(url).hostname
        try:
            if host not in policies:
                parser = RobotFileParser()
                try:
                    _, _, _, robots = read(f"https://{host}/robots.txt", HOSTS)
                except HTTPError as error:
                    if error.code not in (404, 410):
                        raise
                    robots = ""
                parser.parse(robots.splitlines())
                policies[host] = parser
            if not policies[host].can_fetch("BrandRadar", url):
                print(f"robots excluded: {url}")
                continue
            status, mime, address, content = read(url, HOSTS)
            if kind == "listing":
                parser = Links(address)
                parser.feed(content)
                listings += parser.rows
            else:
                feeds += [(title, urljoin(address, link), day) for title, link, day, *_ in feed_entries(content)]
            print(f"{status} {mime} {address}")
        except (OSError, ValueError, SyntaxError) as error:
            print(f"{type(error).__name__} {url}: {error}")
        time.sleep(1)
    reports = {}
    for case, terms in CASES.items():
        def matches(item):
            return all(re.search(pattern, item[0], re.I) for pattern in terms)
        def matches_in(rows):
            return list({url: (title[:145], url, day) for title, url, day in rows if matches((title, url, day))}.values())[:5]
        reports[case] = (matches_in(feeds), matches_in(listings))
    print(f"::notice title=Seven public list and RSS outcomes::{reports}")


if __name__ == "__main__":
    audit()
    from wiki_timeline import WikiTimeline
    wiki = "https://www.chinesefoodwiki.org/Drink_IP_Collab_Timeline"
    _, _, address, body = read(wiki, {"www.chinesefoodwiki.org"})
    timeline = WikiTimeline(address)
    timeline.feed(body)
    print(f"::notice title=Wiki timeline structure::{address}; rows={len(timeline.rows)}; license/navigation={sorted(timeline.navigation)}; first rows={timeline.rows[:3]}")
    # One annotation avoids the runner's per-step cap while keeping all seven outcomes available.
    found = {}
    for case, terms in CASES.items():
        found[case] = [(cells[:4], cells[4][:560], refs) for cells, refs in timeline.rows if len(cells) >= 5 and
                       all(re.search(pattern, " ".join(cells[:3]), re.I) for pattern in terms)][:3]
    print(f"::notice title=Seven wiki case matches::{found}")
    from diagnose import InspectPage
    for url in ("https://www.chinesefoodwiki.org/About_Us", "https://www.chinesefoodwiki.org/Chinese_Food_Wiki:About"):
        _, _, _, text = read(url, {"www.chinesefoodwiki.org"})
        page = InspectPage()
        page.feed(text)
        notes = [part[:480] for part in page.text if re.search(r"copyright|licen[cs]|reuse|Creative Commons|all rights reserved", part, re.I)]
        print(f"{url}: {notes[:8]}")
