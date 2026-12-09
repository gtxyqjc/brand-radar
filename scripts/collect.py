"""Collect explicitly verified public feeds and preserve previously discovered items."""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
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

ROOT = Path(__file__).resolve().parents[1]
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
RULES = (
    ("collab", r"联名|聯名|\bcollaborat(?:ion|ions|es|e)\b|\bteam(?:s|ed)? up\b"),
    ("limited", r"限量|限定|周边|周邊|\blimited.edition\b|\bmerchandise\b"),
    ("event", r"快闪|快閃|展览|展覽|活动|活動|\bpop.up\b|\bexhibition\b|\bin.store event\b"),
    ("launch", r"新品|推出|发售|發售|发布|發布|\b(?:introduces?|unveils?|launch(?:es|ed)?|new (?:collection|product))\b"),
)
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


def items_from_feed(data, source, now):
    # Only UTF-8 feeds are supported; never process XML declarations that define entities.
    decoded = data.decode("utf-8-sig")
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
    if not nodes:
        raise ValueError("empty feed; previous data retained")
    parsed_count = 0
    found = []
    for node in nodes:
        title = child_text(node, "title")
        link = next(
            (element.get("href") or element.text for element in node
             if local(element.tag) == "link" and element.get("rel", "alternate") == "alternate"
             and (element.get("href") or element.text)), "",
        )
        link = urljoin(source["url"], link.strip())
        url = canonical(link, source.get("articleHosts", source["allowedHosts"]))
        if not title or not url:
            continue
        parsed_count += 1
        category = next((key for key, rule in RULES if re.search(rule, title, re.I)), None)
        if not category:
            continue
        found.append({
            "id": hashlib.sha256(url.encode()).hexdigest()[:24],
            "brandId": source["brandId"],
            "sourceId": source["id"],
            "sourceName": source["name"],
            "title": title,
            "category": category,
            "url": url,
            "publishedAt": publication_date(child_text(node, "pubDate", "published", "date")),
            "firstSeenAt": now,
            "eventDate": None,
        })
    if not parsed_count:
        raise ValueError("feed has no items with both title and verified-host article URL")
    return found


def collect(previous, sources, now, download=fetch):
    articles = {item["id"]: item for item in previous["articles"]}
    by_url = {item["url"]: item for item in articles.values()}
    checks = dict(previous["checks"])
    last_success = previous["lastSuccessfulCheckAt"]
    next_request = {}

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
            if source.get("format") not in ("rss", "atom"):
                raise ValueError("unsupported configured feed format")
            items = items_from_feed(download(source, pause), source, now)
            for item in items:
                existing = by_url.get(item["url"])
                if existing:
                    # Do not erase an explicit event date, original attribution or discovery timestamp.
                    if existing.get("publishedAt") is None and item["publishedAt"]:
                        articles[existing["id"]] = dict(existing, publishedAt=item["publishedAt"])
                        by_url[item["url"]] = articles[existing["id"]]
                else:
                    articles[item["id"]] = item
                    by_url[item["url"]] = item
            check.update(status="success", lastSuccessAt=now, matched=len(items))
            check.pop("error", None)
            last_success = now
            logging.info("%s: %d matching items", key, len(items))
        except (ValueError, OSError, HTTPException, ET.ParseError) as error:
            # Keep the persisted diagnostic safe and succinct; do not include upstream URLs or bodies.
            detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
            check.update(status="error", error=detail)
            logging.warning("%s: %s; retaining previous data", key, detail)
        checks[key] = check
    return {
        "schemaVersion": 1,
        "lastSuccessfulCheckAt": last_success,
        "articles": sorted(articles.values(), key=lambda i: (i["firstSeenAt"], i["id"]), reverse=True),
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    target = ROOT / "public/data/snapshot.json"
    previous = json.loads(target.read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
    enabled = sum(source["status"] == "verified_auto" for source in sources)
    logging.info("%d verified feeds enabled", enabled)
    result = collect(previous, sources, utc(datetime.now(timezone.utc)))
    if not args.dry_run and result != previous:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
        Path(file.name).replace(target)


if __name__ == "__main__":
    main()
