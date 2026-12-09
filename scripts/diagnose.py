"""Probe only review-listed public endpoints, without writing collection data."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

from collect import MAX_BYTES, VerifiedRedirect, local, trusted_url

ROOT = Path(__file__).resolve().parents[1]
AGENT = "BrandRadar/1.0 (+https://github.com/gtxyqjc/brand-radar)"


class InspectPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []
        self.metadata = {}
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("content"):
            name = attrs.get("property") or attrs.get("name") or ""
            if name in ("og:title", "og:description", "article:published_time", "description"):
                self.metadata[name] = attrs["content"][:300]
        if tag in ("a", "link") and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.text.append(data.strip())


def read(url, allowed_hosts):
    if not trusted_url(url, allowed_hosts):
        raise ValueError("URL outside review host set")
    opener = build_opener(VerifiedRedirect(allowed_hosts, lambda _url: None))
    with opener.open(Request(url, headers={"User-Agent": AGENT}), timeout=10) as response:
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("response exceeds size limit")
        return response.status, response.headers.get_content_type(), response.geturl(), body.decode("utf-8-sig", errors="replace")


def describe_error(error):
    if isinstance(error, HTTPError):
        return f"HTTP {error.code} / {error.headers.get_content_type()} / {error.reason}"
    return f"{type(error).__name__}: {error}"


def inspect(candidate):
    url = candidate["url"]
    parts = urlsplit(url)
    host_urls = [candidate.get(key) or url for key in ("url", "siteUrl", "termsUrl")]
    hosts = {urlsplit(value).hostname for value in host_urls}
    # Common apex ↔ www redirects are permitted among these explicitly listed domains.
    hosts |= {host.removeprefix("www.") if host.startswith("www.") else "www." + host for host in hosts}
    robots_result = "unknown"
    try:
        status, mime, _, body = read(f"https://{parts.netloc}/robots.txt", hosts)
        robots = RobotFileParser()
        robots.parse(body.splitlines())
        allows = robots.can_fetch("BrandRadar", url)
        robots_result = f"{status}, {'allow' if allows else 'disallow'}"
    except (OSError, ValueError) as error:
        allows = isinstance(error, HTTPError) and error.code in (404, 410)
        robots_result = describe_error(error)
    results = [f"robots: {robots_result}"]
    if allows:
        try:
            status, mime, address, body = read(url, hosts)
            results.append(f"{status} {mime} {address}")
            if candidate["format"] == "html":
                page = InspectPage()
                page.feed(body)
                links = sorted({link for link in page.links if re.search(candidate["linkPattern"], link)})
                results.append(f"HTML candidates: {len(links)}; sample: {' '.join(links[:4])}")
                if candidate["id"] in ("socialbeta", "brandstar-radar"):
                    expected_path = "/campaign/29194" if candidate["id"] == "socialbeta" else "/select/11078"
                    results.append(f"acceptance case found in page links: {any(urlsplit(link).path.rstrip('/') == expected_path for link in links)}")
                if candidate.get("textPattern"):
                    evidence = [part[:260] for part in page.text if re.search(candidate["textPattern"], part, re.I)]
                    results.append(f"matched text: {' | '.join(evidence[:10])}")
                if candidate.get("details"):
                    results.append(f"metadata: {page.metadata}")
                    feeds = sorted({link for link in page.links if re.search(r"rss|feed|sitemap|terms|agreement|copyright|about|privacy|service", link, re.I)})
                    results.append(f"discovery/policy links: {' '.join(feeds[:18])}")
                    if candidate["id"].endswith("-case"):
                        clues = [part[:260] for part in page.text if re.search(r"Barbour|斗篷|2026[.年/-]|12月\s*9", part, re.I)]
                        results.append(f"case evidence: {' | '.join(clues[:10])}")
            else:
                if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", body, re.I):
                    raise ValueError("unsupported XML declaration")
                root = ET.fromstring(body)
                count = sum(local(node.tag) in (("url", "sitemap") if candidate["format"] == "sitemap" else ("item", "entry")) for node in root.iter())
                results.append(f"XML {local(root.tag)}: {count} entries")
                if candidate.get("details"):
                    titles = [(node.text or "").strip() for node in root.iter() if local(node.tag) == "title"]
                    results.append(f"titles: {' | '.join(titles[:15])}")
                    if candidate["format"] == "sitemap":
                        locs = [node.text for node in root.iter() if local(node.tag) == "loc" and node.text]
                        results.append(f"locs: {' '.join(locs[:25])}")
        except (OSError, ValueError, ET.ParseError) as error:
            results.append(describe_error(error))
    else:
        results.append("Feed request skipped: robots policy denied or unavailable.")
    for key in ("siteUrl", "termsUrl"):
        target = candidate.get(key)
        if not target or target == url:
            continue
        try:
            status, mime, address, body = read(target, hosts)
            page = InspectPage()
            page.feed(body)
            if key == "siteUrl":
                links = sorted({link for link in page.links if re.search(r"rss|/feed/?$", link, re.I)})
                policy_links = sorted({link for link in page.links if re.search(r"terms|legal|disclaimer|privacy|copyright|/rules|/agreement|\babout\b|\bcontact\b", link, re.I)})[:15]
                results.append(f"official page {status} {mime} {address}; RSS links: {' '.join(links[:5])}; policy links: {' '.join(policy_links)}")
                if "/rss" in address:
                    notes = [text[:320] for text in page.text if re.search(r"RSS.{0,60}(free|subscrib|syndicat|website)|订阅", text, re.I)]
                    results.extend(notes[:5])
            else:
                pattern = r"robots?\b|spider|crawl|scrap|text.and.data|syndicat|redistribut|RSS.{0,50}(feed|use)|知识产权|自动化|使用内容|未经|版权|授权|开放|转载|抓取|订阅|复制|自动.{0,20}(获取|访问)"
                notes = [part[:500] for part in page.text if re.search(pattern, part, re.I)]
                results.append(f"terms {status} {address}: {' | '.join(notes[:5]) or 'manual review needed'}")
        except (OSError, ValueError) as error:
            results.append(f"{key}: {describe_error(error)}")
    return candidate["id"], results


def main():
    candidate_path = os.environ.get("AUDIT_CONFIG", "config/source-candidates.json")
    candidates = json.loads((ROOT / candidate_path).read_text())
    part = int(os.environ.get("AUDIT_PART", "0"))
    candidates = candidates[part * 8:(part + 1) * 8]
    summary = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for key, details in pool.map(inspect, candidates):
            summary.append(f"### {key}\n\n" + "\n".join(f"- {detail}" for detail in details))
            message = " | ".join(details).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            # Warnings are collected in check annotations; the full evidence stays in the summary and logs.
            print(f"::notice title=Source audit {key}::{message}")
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as file:
            file.write("\n\n".join(summary) + "\n")


if __name__ == "__main__":
    main()
