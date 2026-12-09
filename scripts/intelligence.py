"""Classify and deduplicate consumer intelligence without inventing event details."""
from datetime import date
import re
import unicodedata
from urllib.parse import urlsplit

COLLAB = re.compile(r"联名|聯名|合作系列|合作推出|共同推出|携手推出|联合打造|\bcollab(?:oration|orations|orates)?\b|\bteams? up\b", re.I)
CROSS = re.compile(r"×|✕|\s[xX]\s|\s[Xx]［")
PRODUCT = re.compile(r"宠物|寵物|斗篷|围巾|球鞋|鞋履|鞋款|奶茶|咖啡|套餐|盲盒|毛绒|玩偶|挂件|杯套|杯具|礼盒|套装|香氛|香水|服饰|外套|帽衫|限定系列|联名系列|潮玩|周边|首店|快闪|手机壳|相机|无人机|\bsneakers?\b|\bplush\b|\bcollection\b|\bmerchandise\b|\baccessories\b", re.I)
EVENT = re.compile(r"快闪|快閃|展览|展覽|线下活动|線下活動|见面会|首店开业|焕新开业|限时空间|限時空間|\bpop[ -]up\b|\bexhibition\b|\bin.store event\b", re.I)
LIMITED = re.compile(r"限定|限量|周边|周邊|专属礼赠|\blimited[ -]edition\b|\bmerchandise\b", re.I)
LAUNCH = re.compile(r"新品|实物发售|推出|发售|發售|发布|發布|开售|開售|登场|上市|上架|亮相|开业|\b(?:introduces?|unveils?|launch(?:es|ed)?|new (?:collection|product))\b", re.I)
TECH_GENERAL = re.compile(r"\b(?:PS[45]|iOS|iPadOS|macOS|watchOS|beta|firmware|rumou?rs?|financing|game|App Store|podcasts?)\b|软件更新|测试版|传闻|固件|播客|融资|财报|系统更新|玩游戏", re.I)
HARDWARE = re.compile(r"\b(?:iPhone|iPad|MacBook|AirPods|Apple Watch|camera|headphones|drone|case)\b|手机壳|相机|无人机|耳机", re.I)
MARKETS = {
    "中国大陆": r"中国大陆|中国内地|大陆地区|中国市场|全国发售|全国门店|中国区",
    "上海": r"上海",
    "北京": r"北京",
    "广州": r"广州",
    "深圳": r"深圳",
    "成都": r"成都",
    "中国香港": r"中国香港|香港",
    "全球": r"全球发售|全球同步|全球上市|worldwide release|available worldwide",
}
DATE = r"(?P<year>20\d{2})\s*(?:年|[-./])\s*(?P<month>\d{1,2})\s*(?:月|[-./])\s*(?P<day>\d{1,2})\s*(?:日|号)?"
EVENT_SIGNAL = r"发售|開售|开售|上市|开幕|開幕|开业|正式上线|活动开始|活动时间|发售时间|举办|舉辦|开放预订|开启预售|上新"
PRODUCT_MARKERS = {
    "宠物斗篷": r"(?:宠物|寵物|小狗|狗狗|dog).{0,18}(?:斗篷|cape)|(?:斗篷|cape).{0,18}(?:宠物|寵物|dog|狗)",
    "限定杯具": r"限定.{0,8}(?:马克杯|咖啡杯|随行杯)|(?:马克杯|咖啡杯|随行杯).{0,8}限定",
    "毛绒挂件": r"(?:毛绒|毛絨).{0,10}(?:挂件|掛件)",
}
TECH_BRANDS = {"tech-01", "tech-06", "tech-08", "tech-09"}


def category_for(title, brand_ids):
    if COLLAB.search(title) or (len(brand_ids) >= 2 and CROSS.search(title)):
        return "collab"
    for category, pattern in (("limited", LIMITED), ("event", EVENT), ("launch", LAUNCH)):
        if pattern.search(title):
            return category
    return None


def relevance(title, category, brand_ids):
    """Give consumer campaigns priority and put ordinary tech in the archive."""
    tech_only = bool(brand_ids) and set(brand_ids) <= TECH_BRANDS
    if category == "collab" and (not tech_only or PRODUCT.search(title)):
        return "consumer"
    if category in ("event", "limited") and (not tech_only or PRODUCT.search(title)):
        return "consumer"
    if category == "launch" and (not tech_only or HARDWARE.search(title)) and not TECH_GENERAL.search(title):
        return "consumer"
    return "archive"


def explicit_event_date(text, published=None):
    matches = set()
    for segment in re.split(r"[。！？\n;；]", text):
        pattern = DATE
        if published and re.fullmatch(r"20\d{2}-\d{2}-\d{2}(?:T.*)?", published):
            pattern = r"(?:(?P<year>20\d{2})\s*(?:年|[-./])\s*)?(?P<month>\d{1,2})\s*(?:月|[-./])\s*(?P<day>\d{1,2})\s*(?:日|号)"
        for match in re.finditer(pattern, segment):
            if not re.search(EVENT_SIGNAL, segment[max(0, match.start() - 12):match.end() + 14]):
                continue
            try:
                year, month, day = match.group("year", "month", "day")
                if year is None:
                    # Infer a missing year only in the publication month.
                    if int(month) != int(published[5:7]):
                        continue
                    year = published[:4]
                matches.add(date(int(year), int(month), int(day)).isoformat())
            except ValueError:
                continue
    return next(iter(matches)) if len(matches) == 1 else None


def markets_in(text):
    return [market for market, pattern in MARKETS.items() if re.search(pattern, text, re.I)]


def campaign_marker(text):
    return next((label for label, pattern in PRODUCT_MARKERS.items() if re.search(pattern, text, re.I)), None)


def title_bigrams(title):
    folded = unicodedata.normalize("NFKC", title).casefold()
    token = "".join(char for char in folded if char.isalnum())
    return {token[i:i+2] for i in range(len(token) - 1)}


def same_campaign(left, right):
    if left["category"] != "collab" or right["category"] != "collab":
        return False
    left_brands = set(left.get("brandIds", [left["brandId"]]))
    right_brands = set(right.get("brandIds", [right["brandId"]]))
    if len(left_brands) < 2 or left_brands != right_brands:
        return False
    if left.get("eventDate") and right.get("eventDate") and left["eventDate"] != right["eventDate"]:
        return False
    left_date = left.get("eventDate") or (left.get("publishedAt") or "")[:10]
    right_date = right.get("eventDate") or (right.get("publishedAt") or "")[:10]
    if not left_date or not right_date or abs((date.fromisoformat(left_date) - date.fromisoformat(right_date)).days) > 10:
        return False
    if left.get("campaignMarker") and left["campaignMarker"] == right.get("campaignMarker"):
        return True
    a = title_bigrams(left["title"])
    b = title_bigrams(right["title"])
    return bool(a and b) and len(a & b) / len(a | b) >= 0.66


def citation(item):
    return {"sourceId": item["sourceId"], "name": item["sourceName"], "url": item["url"], "title": item["title"], "ingest": item.get("ingest", "automatic")}


def combine_reports(previous, incoming):
    result = dict(previous)
    references = [*previous.get("references", [citation(previous)]), *incoming.get("references", [citation(incoming)])]
    by_url = {}
    for ref in references:
        url = urlsplit(ref["url"])._replace(fragment="").geturl()
        if url not in by_url or ref.get("ingest") == "automatic":
            by_url[url] = ref
    result["references"] = list(by_url.values())
    if incoming.get("ingest") == "automatic":
        result["ingest"] = "automatic"
    result["brandIds"] = list(dict.fromkeys([*previous.get("brandIds", [previous["brandId"]]), *incoming.get("brandIds", [incoming["brandId"]])]))
    for key in ("publishedAt", "publishedOn", "eventDate", "city", "regions", "campaignMarker", "summaryZh", "titleZh", "imageUrl", "imageAlt"):
        if incoming.get(key) and not result.get(key):
            result[key] = incoming[key]
    return result
