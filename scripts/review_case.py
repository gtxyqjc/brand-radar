"""One-off acceptance audit: discover real links, then compare the publishers' metadata."""
from datetime import datetime, timezone
import re
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError

from article_metadata import story_metadata
from collect import brands_in, canonical
from diagnose import InspectPage, read
from intelligence import campaign_marker, category_for, explicit_event_date, markets_in, same_campaign

CASES = (
    ("https://socialbeta.com/", "/campaign/29194"),
    ("https://radar.brandstar.com.cn/", "/select/11078/"),
)
HOSTS = {"socialbeta.com", "radar.brandstar.com.cn", "www.brandstar.com.cn"}


def allowed(url):
    try:
        host = urlsplit(url).hostname
        _, _, _, robots = read(f"https://{host}/robots.txt", HOSTS)
    except HTTPError as error:
        return error.code in (404, 410)
    parser = RobotFileParser()
    parser.parse(robots.splitlines())
    return parser.can_fetch("BrandRadar", url)


def inspect(home, expected):
    if not allowed(home):
        raise ValueError("listing excluded by robots.txt")
    _, _, _, listing = read(home, HOSTS)
    page = InspectPage()
    page.feed(listing)
    found = next((url for url in (canonical(urljoin(home, link), HOSTS) for link in page.links)
                  if url and urlsplit(url).path.rstrip("/") == expected.rstrip("/")), None)
    if not found or not allowed(found):
        raise ValueError("expected link not found or excluded by robots.txt")
    _, _, _, html = read(found, HOSTS)
    title, published, body = story_metadata(html)
    ids = brands_in(title, "", {})
    event_date = explicit_event_date(body, published)
    item = dict(title=title, url=found, category=category_for(title, ids), brandIds=ids, brandId=ids[0] if ids else "",
                publishedAt=published, eventDate=event_date, campaignMarker=campaign_marker(title + " " + body),
                regions=markets_in(body))
    print(f"::notice title=Live case evidence::{item}")
    return item


if __name__ == "__main__":
    left, right = (inspect(home, path) for home, path in CASES)
    match = same_campaign(left, right)
    print(f"::notice title=Cross-publisher comparison::same campaign={match}; checked {datetime.now(timezone.utc).isoformat()}")
    if not match or not left["eventDate"] or left["eventDate"] != right["eventDate"] or len(left["brandIds"]) != 2:
        raise SystemExit("Real sources did not establish a common dated two-brand campaign")
