"""Validate reviewed facts, attribution and image rights for editorial imports."""
from datetime import date
import re
from urllib.parse import urlsplit


def clean(value, label, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"invalid editorial {label}")
    return value.strip()


def validate_day(value):
    if value is not None and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) or date.fromisoformat(value).isoformat() != value):
        raise ValueError("invalid editorial date")
    return value


def reviewed_item(record, sources, known_brands, now, canonical, marker, digest):
    title = clean(record["title"], "title", 300)
    title_zh = clean(record.get("titleZh", title), "Chinese title", 300)
    summary = clean(record["summaryZh"], "summary", 320)
    ids = list(dict.fromkeys(record["brandIds"]))
    if not ids or not set(ids) <= known_brands:
        raise ValueError("unregistered editorial brand")
    category = record["category"]
    if category not in {"collab", "limited", "event", "launch"} or category == "collab" and len(ids) < 2:
        raise ValueError("invalid editorial category or collaboration partners")
    review = record["review"]
    review_day = validate_day(review["date"])
    if not review_day or review_day > now[:10]:
        raise ValueError("invalid review day")
    clean(review["basis"], "review basis", 700)
    refs = []
    for entry in record["references"]:
        source = sources[entry["sourceId"]]
        if source["status"] not in ("verified_link", "verified_auto"):
            raise ValueError("an editorial reference requires an audited publisher")
        hosts = source.get("articleHosts") or source.get("allowedHosts") or [urlsplit(source["siteUrl"]).hostname]
        url = canonical(entry["url"], hosts)
        if not url:
            raise ValueError("invalid editorial reference host")
        original = clean(entry["title"], "original reference title", 300)
        refs.append({"sourceId": source["id"], "name": source["name"], "url": url, "title": original, "ingest": "editorial"})
    if not refs or len({ref["url"] for ref in refs}) != len(refs):
        raise ValueError("missing or duplicated editorial references")
    first = refs[0]
    item = {
        "id": digest(first["url"]), "sourceId": first["sourceId"], "sourceName": first["name"],
        "sourceKind": sources[first["sourceId"]].get("kind", "media"), "brandId": ids[0], "brandIds": ids,
        "title": title, "titleZh": title_zh, "summaryZh": summary, "priority": "consumer", "url": first["url"],
        "references": refs, "ingest": "editorial", "reviewedAt": review_day,
        "eventDate": validate_day(record.get("eventDate")), "publishedAt": None, "firstSeenAt": now,
        "publishedOn": validate_day(record.get("publishedOn")),
        "regions": [clean(region, "region", 32) for region in record.get("regions", [])],
        "category": category, "campaignMarker": marker(title_zh + " " + summary),
    }
    if record.get("image"):
        image = record["image"]
        values = [urlsplit(image[key]) for key in ("url", "licenseUrl")]
        if any(value.scheme != "https" or not value.hostname or value.username or value.password for value in values):
            raise ValueError("image and reuse permission require public HTTPS URLs")
        item.update(imageUrl=image["url"], imageAlt=clean(image["alt"], "image alt", 200),
                    imageLicense=image["licenseUrl"], imageCredit=clean(image["credit"], "image credit", 120))
    return item
