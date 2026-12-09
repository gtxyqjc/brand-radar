"""Extract metadata from reviewed public HTML listings; do not fetch individual pages."""
from html.parser import HTMLParser
import json
import re


class Listing(HTMLParser):
    def __init__(self, link_pattern):
        super().__init__()
        self.pattern = re.compile(link_pattern) if link_pattern else None
        self.anchor = None
        self.json_text = None
        self.entries = []
        self.structured = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.json_text = []
        if tag == "a" and self.pattern and self.pattern.search(attrs.get("href") or ""):
            self.anchor = {"url": attrs["href"], "text": [], "date": None}
        if tag == "time" and self.anchor:
            self.anchor["date"] = attrs.get("datetime")

    def handle_data(self, data):
        if self.json_text is not None:
            self.json_text.append(data)
        elif self.anchor:
            self.anchor["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.json_text is not None:
            try:
                value = json.loads("".join(self.json_text))
                self.structured.extend(structured_articles(value))
            except (ValueError, RecursionError):
                pass
            self.json_text = None
        if tag == "a" and self.anchor:
            title = " ".join(" ".join(self.anchor["text"]).split())
            if len(title) >= 8:
                self.entries.append((title, self.anchor["url"], self.anchor["date"], ""))
            self.anchor = None


def structured_articles(value):
    if isinstance(value, list):
        for item in value:
            yield from structured_articles(item)
    elif isinstance(value, dict):
        kind = value.get("@type", [])
        kinds = [kind] if isinstance(kind, str) else kind if isinstance(kind, list) else []
        if any(item in kinds for item in ("NewsArticle", "Article", "BlogPosting", "PressRelease")):
            title = value.get("headline")
            link = value.get("url") or value.get("mainEntityOfPage")
            if isinstance(link, dict):
                link = link.get("@id") or link.get("url")
            date = value.get("datePublished")
            if isinstance(title, str) and isinstance(link, str):
                yield (title.strip(), link, date if isinstance(date, str) else None, "")
        for key in ("@graph", "itemListElement", "item", "mainEntity"):
            yield from structured_articles(value.get(key))


def html_entries(decoded, source):
    if not source.get("linkPattern"):
        raise ValueError("HTML source requires an audited article-link pattern")
    parser = Listing(source["linkPattern"])
    parser.feed(decoded)
    # Prefer explicit publication metadata over unstructured links.
    return [item for item in parser.structured + parser.entries if parser.pattern.search(item[1])]
