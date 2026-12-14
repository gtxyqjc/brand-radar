"""Collect explicitly verified public feeds and preserve previously discovered items."""
import argparse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html import unescape
from http.client import HTTPException
import json
import logging
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET

if __package__:
    from .article_metadata import html_entries
    from .editorial import reviewed_item
    from .consumer_taxonomy import classify
    from .intelligence import campaign_marker, category_for, combine_reports, explicit_event_date, markets_in, relevance, same_campaign
else:
    from article_metadata import html_entries
    from editorial import reviewed_item
    from consumer_taxonomy import classify
    from intelligence import campaign_marker, category_for, combine_reports, explicit_event_date, markets_in, relevance, same_campaign

ROOT = Path(__file__).resolve().parents[1]
BRANDS = json.loads((ROOT / "config/brand-radar-selected.json").read_text(encoding="utf-8"))["brands"] + json.loads((ROOT / "config/partner-brands.json").read_text(encoding="utf-8"))
COMMON_ALIASES = {
    "coffee-03": ["瑞幸", "Luckin"], "coffee-05": ["蓝瓶"],
    "food-04": ["昔客堡"], "fashion-05": ["无印良品"], "toys-04": ["乐高", "樂高"],
    "toys-01": ["泡泡瑪特", "POPMART", "NYOTA", "LABUBU", "SKULLPANDA"],
    "ip-01": ["Hello Kitty", "凯蒂猫", "库洛米", "大耳狗"],
    "sports-10": ["Arc'teryx"], "coffee-12": ["奈雪"], "ip-10": ["哈利波特"],
}
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
MAX_BYTES = 2_000_000


def utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def publication_date(value):
    if not value:
        return None
    for parser in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            result = parser(value)
            if result and result.tzinfo is not None:
                return utc(result)
        except (ValueError, TypeError, OverflowError):
            continue
    return None


def trusted_url(value, hosts):
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or parsed.hostname not in hosts or parsed.username
                or parsed.password or parsed.port not in (None, 443)
                or any(ord(char) <= 32 for char in value) or "\\" in value):
            return None
        return parsed
    except ValueError:
        return None


def canonical(value, hosts):
    parsed = trusted_url(value, hosts)
    if parsed is None:
        return None
    params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
              if not k.lower().startswith("utm_") and k.lower() not in TRACKING]
    return urlunsplit(("https", parsed.hostname, parsed.path or "/", urlencode(sorted(params)), ""))


class VerifiedRedirect(HTTPRedirectHandler):
    max_redirections = 3
    max_repeats = 1

    def __init__(self, hosts, pause):
        self.hosts = hosts
        self.pause = pause

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted_url(newurl, self.hosts):
            raise ValueError("redirect outside verified hosts")
        self.pause(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(source, pause):
    url, hosts = source["url"], source["allowedHosts"]
    if not trusted_url(url, hosts):
        raise ValueError("feed URL outside verified hosts")
    opener = build_opener(VerifiedRedirect(hosts, pause))
    for attempt in range(2):
        pause(url)
        request = Request(url, headers={"User-Agent": "BrandRadar/1.0 (+https://github.com/gtxyqjc/brand-radar)"})
        try:
            with opener.open(request, timeout=12) as response:
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError("feed exceeds size limit")
                return data
        except HTTPError as error:
            if attempt or error.code not in (500, 502, 503, 504) or error.headers.get("Retry-After"):
                raise
        except (OSError, HTTPException):
            if attempt:
                raise
        time.sleep(2)
    raise RuntimeError("feed retry exhausted")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def child_text(node, *names):
    for name in names:
        for child in node:
            if local(child.tag) == name:
                return " ".join("".join(child.itertext()).split())
    return ""


def brands_in(title, hint, source):
    official = source.get("brandId")
    matches = [official] if official else []
    for brand in BRANDS:
        if not brand["enabled"] or brand["id"] in matches:
            continue
        aliases = [brand["name"], *brand["aliases"], *COMMON_ALIASES.get(brand["id"], []), *source.get("brandAliases", {}).get(brand["id"], [])]
        for alias in aliases:
            # Short English tokens such as "On" are ambiguous in news copy.
            if alias.isascii() and len(alias.strip()) < 3:
                continue
            pattern = re.escape(alias)
            if alias.isascii():
                pattern = rf"(?<![a-z0-9]){pattern}(?![a-z0-9])"
            if re.search(pattern, title + " " + hint, re.I):
                matches.append(brand["id"])
                break
    return matches


def feed_entries(decoded):
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", decoded, re.I):
        raise ValueError("feed contains an unsupported XML declaration")
    root = ET.fromstring(decoded)
    if local(root.tag) == "feed":
        nodes = [node for node in root if local(node.tag) == "entry"]
    elif local(root.tag) == "rss":
        nodes = [node for channel in root if local(channel.tag) == "channel"
                 for node in channel if local(node.tag) == "item"]
    else:
        raise ValueError("unsupported feed format")
    for node in nodes:
        link = next(
            (element.get("href") or element.text for element in node
             if local(element.tag) == "link" and element.get("rel", "alternate") == "alternate"
             and (element.get("href") or element.text)), "",
        )
        tags = [child_text(node, "category"), *(child.text.strip() for child in node if local(child.tag) == "category" and child.text)]
        yield (
            child_text(node, "title"), link,
            child_text(node, "pubDate", "published", "date"),
            child_text(node, "description", "summary", "encoded")[:800],
            list(dict.fromkeys(tag for tag in tags if tag)),
        )


def items_from_feed(data, source, now):
    decoded = data.decode("utf-8-sig")
    entries = html_entries(decoded, source) if source.get("format") == "html" else feed_entries(decoded)
    parsed_count = 0
    found = {}
    for entry in entries:
        title, link, published, hint = entry[:4]
        tags = entry[4] if len(entry) == 5 else []
        if not link:
            continue
        link = urljoin(source["url"], link.strip())
        url = canonical(link, source.get("articleHosts", source["allowedHosts"]))
        if not title or not url:
            continue
        parsed_count += 1
        plain_hint = unescape(re.sub(r"<[^>]*>", " ", hint))
        # Incidental names in long descriptions are not collaboration partners.
        matched = brands_in(title, "", source)
        if len(matched) == 1 and re.search("联名|联动|×", title) and not source.get("brandId"):
            partners = brands_in(title, plain_hint[:95], source)
            if len(partners) == 2:
                matched = partners
        if not matched and not source.get("brandId"):
            matched = brands_in("", " ".join(tags) + " " + plain_hint[:90], source)
        category = category_for(title, matched)
        if not category and tags:
            category = category_for(" ".join(tags), matched)
        if not matched or not category or url in found:
            continue
        tier = relevance(title, category, matched)
        if source.get("consumerOnly") and tier != "consumer":
            continue
        date_value = publication_date(published)
        context = title + "。" + plain_hint
        event_date = explicit_event_date(context, date_value)
        # An origin adjective (e.g. a UK brand) is not an activity market.
        markets = markets_in(title) if not event_date else markets_in(context)
        forecast = bool(event_date and re.search("预计|据传|网传|有望|有消息称|或将", context))
        facts = []
        if event_date and not forecast:
            facts.append("活动或发售日期：" + event_date)
        if markets:
            facts.append("适用地区：" + "、".join(markets))
        cities = [city for city in ("上海", "北京") if city in markets] if category == "event" else []
        found[url] = {
            "id": hashlib.sha256(url.encode()).hexdigest()[:24],
            "brandId": matched[0],
            "brandIds": matched,
            "sourceId": source["id"],
            "sourceName": source["name"],
            "sourceKind": source.get("kind", "official"),
            "title": title,
            "category": category,
            "url": url,
            "publishedAt": date_value,
            "firstSeenAt": now,
            "lastCheckedAt": now,
            "sourceTags": tags,
            "eventDate": None if forecast else event_date,
            **({"expectedOn": event_date} if forecast else {}),
            "priority": tier,
            "ingest": "automatic",
            "regions": markets,
            "campaignMarker": campaign_marker(context),
            **({"summaryZh": "。".join(facts) + "。"} if facts else {}),
            **({"city": cities[0]} if len(cities) == 1 else {}),
        }
    if not parsed_count:
        raise ValueError("source has no items with both title and verified-host article URL")
    return list(found.values())


def subscription_pages(source, check, download, pause, now, backfill_days):
    """Catch up to the last successful RSS watermark even if a run was delayed."""
    body = download(source, pause)
    items = items_from_feed(body, source, now)
    cap = min(60, int(source.get("pageLimit", 1)))
    if cap <= 1:
        return items
    # The watermark includes non-matches, otherwise a quiet brand could force a full scan every hour.
    def dates(data):
        return [value for _, _, day, *_ in feed_entries(data.decode("utf-8-sig"))
                if (value := publication_date(day)) and value <= now]
    page_days = dates(body)
    if not page_days:
        raise ValueError("dated RSS entries required for pagination")
    boundary = utc(datetime.fromisoformat(now) - timedelta(days=backfill_days or (7 if check.get("newestPublishedAt") else 14)))
    if not backfill_days and check.get("newestPublishedAt"):
        boundary = max(boundary, check["newestPublishedAt"])
    high = max(page_days)
    check.pop("pageWarning", None)
    check["pages"] = 1
    for page in range(2, cap + 1):
        if min(page_days) <= boundary:
            break
        url = source["url"] + ("&" if "?" in source["url"] else "?") + f"paged={page}"
        try:
            following = dict(source, url=url)
            body = download(following, pause)
            older = dates(body)
            if not older or min(older) >= min(page_days):
                raise ValueError("non-advancing RSS page")
            extra = items_from_feed(body, following, now)
            items.extend(item for item in extra if item["publishedAt"] and item["publishedAt"] >= boundary)
            check["pages"] = page
            page_days = older
        except (ValueError, OSError, HTTPException, ET.ParseError) as error:
            check["pageWarning"] = f"{page}: {type(error).__name__}"
            logging.warning("%s: incomplete page %s, keeping earlier pages; will retry", source["id"], check["pageWarning"])
            break
    if not check.get("pageWarning"):
        if min(page_days) > boundary:
            check["pageWarning"] = f"{cap}: limit"
        check["newestPublishedAt"] = high
    return items


def identity(url):
    parts = urlsplit(url)
    if parts.hostname in ("www.apple.com.cn", "www.apple.com") and parts.path.startswith("/newsroom/"):
        return ("apple-newsroom", parts.path.rstrip("/"), parts.query)
    return (url,)


def reconcile(history):
    """Reindex old matches after alias changes and retain deep links and all citations."""
    articles, candidates = {}, {}
    # Keep stable public IDs and reviewed facts when a backfill surfaces another report.
    for previous in sorted(history, key=lambda x: (not x.get("reviewedAt"), x["firstSeenAt"])):
        item = dict(previous)
        ids = item.get("brandIds", [item["brandId"]])
        if item.get("ingest") == "automatic" and not item.get("reviewedAt"):
            ids = list(dict.fromkeys([*ids, *brands_in(item["title"], "", {})]))
            item["brandIds"] = ids
            if not item.get("eventDate"):
                item["regions"] = markets_in(item["title"])
                if item.get("summaryZh", "").startswith("适用地区："):
                    item.pop("summaryZh")
            if len(ids) > 1 and category_for(item["title"], ids) == "collab":
                item["category"] = "collab"
        item["priority"] = relevance(item["title"], item["category"], ids)
        bucket = candidates.setdefault(tuple(sorted(ids)), [])
        match = next((key for key in bucket if same_campaign(articles[key], item)), None)
        if match:
            articles[match] = combine_reports(articles[match], item)
        else:
            articles[item["id"]] = item
            bucket.append(item["id"])
    return articles


def enrich(item, details, now):
    # Notes cannot create articles, add sources, change provenance or turn a forecast into a release.
    if item.get("ingest") != "automatic":
        return item
    links = {item["url"], *(ref["url"] for ref in item.get("references", []))}
    for url, facts in details.items():
        if url not in links or not set(facts.get("requires", [])) <= links:
            continue
        if (any(phase["url"] not in links for phase in facts.get("timeline", []))
                or datetime.fromisoformat(facts["reviewedAt"]).date() > datetime.fromisoformat(now).date()):
            raise ValueError("review requires a checked publication")
        if facts.get("expectedOn"):
            datetime.fromisoformat(facts["expectedOn"])
        for key in ("titleZh", "summaryZh", "variants", "acquisition", "regions", "reviewedAt", "expectedOn", "timeline"):
            if key in facts:
                item[key] = facts[key]
    return item


def collect(previous, sources, now, download=fetch, backfill_days=None, editorial=(), details=None):
    articles = reconcile(previous["articles"])
    by_url = {identity(url): item for item in reversed(articles.values())
              for url in [*([item["url"]] if not item.get("primaryReferenceShared") else []),
                          *(ref["url"] for ref in item.get("references", []) if not ref.get("shared"))]}
    checks = {source["id"]: previous["checks"][source["id"]] for source in sources
              if source["status"] == "verified_auto" and source["id"] in previous["checks"]}
    last_success = previous["lastSuccessfulCheckAt"]
    next_request = {}
    cutoff = utc(datetime.fromisoformat(now) - timedelta(days=backfill_days)) if backfill_days else None

    def pause(url):
        host = urlsplit(url).hostname
        time.sleep(max(0, next_request.get(host, 0) - time.monotonic()))
        next_request[host] = time.monotonic() + 2

    for source in sources:
        if source["status"] != "verified_auto":
            continue
        key = source["id"]
        if not source.get("verifiedAt") or not source.get("verificationEvidence"):
            raise ValueError(f"{key}: verification evidence required before enabling collection")
        check = dict(checks.get(key, {}), checkedAt=now)
        try:
            if source.get("format") not in ("rss", "atom", "html"):
                raise ValueError("unsupported configured feed format")
            items = subscription_pages(source, check, download, pause, now, backfill_days)
            if cutoff:
                for archive_url in source.get("archiveUrls", []):
                    page = dict(source, url=archive_url, format=source.get("archiveFormat", source["format"]))
                    try:
                        items.extend(item for item in items_from_feed(download(page, pause), page, now)
                                     if item["publishedAt"] and item["publishedAt"] >= cutoff)
                    except (ValueError, OSError, HTTPException, ET.ParseError) as error:
                        logging.warning("%s: archive %s; retaining main source results", key, type(error).__name__)
                items = [item for item in items if item["publishedAt"] is None or item["publishedAt"] >= cutoff]
            items = list({item["id"]: item for item in items}.values())
            for item in items:
                key_url = identity(item["url"])
                existing = by_url.get(key_url) or next(
                    (stored for stored in articles.values() if same_campaign(stored, item)), None)
                if existing:
                    result = combine_reports(existing, item)
                    articles[existing["id"]] = result
                    by_url[key_url] = result
                    for ref in result["references"]:
                        if not ref.get("shared"):
                            by_url[identity(ref["url"])] = result
                else:
                    articles[item["id"]] = item
                    by_url[key_url] = item
            observed = set(check.get("brandIds", []))
            observed.update(brand for item in items for brand in item["brandIds"])
            check.update(status="success", lastSuccessAt=now, matched=len(items), brandIds=sorted(observed))
            check.pop("error", None)
            last_success = now
            logging.info("%s: %d matching items", key, len(items))
        except (ValueError, OSError, HTTPException, ET.ParseError) as error:
            # Keep the persisted diagnostic safe and succinct; do not include upstream URLs or bodies.
            detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
            check.update(status="error", error=detail)
            logging.warning("%s: %s; retaining previous data", key, detail)
        checks[key] = check
    for record in editorial:
        item = reviewed_item(record, {source["id"]: source for source in sources},
                             {brand["id"] for brand in BRANDS}, now, canonical, campaign_marker,
                             lambda url: hashlib.sha256(url.encode()).hexdigest()[:24])
        existing = articles.get(item["id"]) or next(
            (by_url[identity(ref["url"])] for ref in item["references"]
             if not ref.get("shared") and identity(ref["url"]) in by_url), None)
        existing = existing or next((stored for stored in articles.values() if same_campaign(stored, item)), None)
        if existing:
            merged = combine_reports(existing, item)
            for key in ("titleZh", "summaryZh", "publishedOn", "regions", "reviewedAt", "eventDate", "endDate", "expectedOn", "acquisition", "variants", "quantity", "imageUrl", "imageAlt", "imageLicense", "imageCredit"):
                if item.get(key):
                    merged[key] = item[key]
            articles[existing["id"]] = merged
            target_item = merged
        else:
            articles[item["id"]] = item
            target_item = item
        for ref in item["references"]:
            if not ref.get("shared"):
                by_url[identity(ref["url"])] = target_item
    return {
        "schemaVersion": 1,
        "lastSuccessfulCheckAt": last_success,
        "articles": sorted((classify(enrich(item, details or {}, now), BRANDS) for item in articles.values()), key=lambda item: item["firstSeenAt"], reverse=True),
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--backfill-days", type=int, choices=range(1, 31), metavar="1–30")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    target = ROOT / "public/data/snapshot.json"
    previous = json.loads(target.read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
    enabled = sum(source["status"] == "verified_auto" for source in sources)
    logging.info("%d verified feeds enabled", enabled)
    editorial = json.loads((ROOT / "config/editorial-intelligence.json").read_text(encoding="utf-8"))
    details = json.loads((ROOT / "config/reviewed-details.json").read_text(encoding="utf-8"))
    result = collect(previous, sources, utc(datetime.now(timezone.utc)), backfill_days=args.backfill_days,
                     editorial=editorial, details=details)
    if not args.dry_run and result != previous:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
        Path(file.name).replace(target)


if __name__ == "__main__":
    main()
