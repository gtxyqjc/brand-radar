"""Classify and deduplicate consumer intelligence without inventing event details."""
from datetime import date
import re
import unicodedata
from urllib.parse import urlsplit

COLLAB = re.compile(r"联名|聯名|联动|聯動|合作系列|合作推出|共同推出|携手推出|联合打造|\bcollab(?:oration|orations|orates)?\b|\bteams? up\b", re.I)
CROSS = re.compile(r"×|✕|(?<=[一-龥])[xX](?=[一-龥])|\s[xX]\s|\s[Xx]［")
PRODUCT = re.compile(r"宠物|寵物|斗篷|围巾|球鞋|鞋履|鞋款|奶茶|咖啡|套餐|盲盒|毛绒|玩偶|挂件|杯套|杯具|礼盒|套装|香氛|香水|服饰|外套|帽衫|限定系列|联名系列|潮玩|周边|首店|快闪|手机壳|相机|无人机|\bsneakers?\b|\bplush\b|\bcollection\b|\bmerchandise\b|\baccessories\b", re.I)
EVENT = re.compile(r"快闪|快閃|展览|展覽|线下活动|線下活動|见面会|首店开业|焕新开业|开设.{0,12}门店|开出.{0,20}(?:首店|门店)|开中国首店|限时空间|限時空間|\bpop[ -]up\b|\bexhibition\b|\bin.store event\b", re.I)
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
    "杭州": r"杭州",
    "郑州": r"郑州",
    "成都": r"成都",
    "哈尔滨": r"哈尔滨",
    "南京": r"南京",
    "日本": r"日本|涩谷|名古屋|东京",
    "美国": r"美国|洛杉矶|纽约|布鲁克林",
    "中国香港": r"中国香港|香港",
    "泰国": r"曼谷|泰国",
    "法国": r"巴黎|法国",
    "韩国": r"韩国|首尔",
    "英国": r"英国|伦敦",
    "全球": r"全球发售|全球同步|全球上市|worldwide release|available worldwide",
}
DATE = r"(?P<year>20\d{2})\s*(?:年|[-./])\s*(?P<month>\d{1,2})\s*(?:月|[-./])\s*(?P<day>\d{1,2})\s*(?:日|号)?"
EVENT_SIGNAL = r"发售|開售|开售|上市|开幕|開幕|开业|上线|活动开始|活动时间|发售时间|举办|舉辦|开放预订|开启预售|上新"
PRODUCT_MARKERS = {
    "宠物斗篷": r"(?:宠物|寵物|小狗|狗狗|dog).{0,18}(?:斗篷|cape)|(?:斗篷|cape).{0,18}(?:宠物|寵物|dog|狗)",
    "限定杯具": r"限定.{0,8}(?:马克杯|咖啡杯|随行杯)|(?:马克杯|咖啡杯|随行杯).{0,8}限定",
    "圣诞联名": r"圣诞.{0,14}联名|联名.{0,14}圣诞",
    "草莓季": r"草莓",
    "毛绒挂件": r"(?:毛绒|毛絨).{0,10}(?:挂件|掛件)",
}
PHASE = re.compile(r"第[一二三四五六七八九十0-9]+[弹彈波批]|返场|返場|\b(?:drop|wave)\s*[1-9][0-9]*\b", re.I)
TECH_BRANDS = {"tech-01", "tech-06", "tech-08", "tech-09"}


def category_for(title, brand_ids):
    if (len(brand_ids) == 2 and re.search(r"与.{1,25}推出|携手.{1,25}推出|和.{1,18}合作", title)):
        return "collab"
    if COLLAB.search(title) or (len(brand_ids) >= 2 and CROSS.search(title)):
        return "collab"
    for category, pattern in (("limited", LIMITED), ("event", EVENT), ("launch", LAUNCH),
                              ("launch", re.compile(r"预告|預告|预售|優惠|优惠|买赠|套券|促销|满减|买一送一"))):
        if pattern.search(title):
            return category
    return None


def relevance(title, category, brand_ids):
    """Give consumer campaigns priority and put ordinary tech in the archive."""
    if re.search(r"业绩|营收|比稿|财报|融资|季度报告|联名汇总|营销方案|策略模型|拆解|股价|营销复盘|大片主角|拍时尚大片|打戏片段|软件更新|app launches|操作系统|固件更新|测试版", title, re.I):
        return "archive"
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
    context = re.sub(r"(英国|美国|日本|法国|韩国).{0,8}品牌|东京迷彩|首尔 Y2K", "", text)
    return [market for market, pattern in MARKETS.items() if re.search(pattern, context, re.I)]


def campaign_marker(text):
    return next((label for label, pattern in PRODUCT_MARKERS.items() if re.search(pattern, text, re.I)), None)


def title_bigrams(title):
    folded = unicodedata.normalize("NFKC", title).casefold()
    token = "".join(char for char in folded if char.isalnum())
    return {token[i:i+2] for i in range(len(token) - 1)}


def same_campaign(left, right):
    left_brands = set(left.get("brandIds", [left["brandId"]]))
    right_brands = set(right.get("brandIds", [right["brandId"]]))
    if left["category"] == right["category"] == "event" and left_brands == right_brands:
        # A genuinely shared venue is necessary to merge store openings.
        def venue(item):
            return set(re.findall(r"布鲁克林|涩谷|原宿|三里屯|南京西路|新天地|愚园路", item["title"]))
        return bool(venue(left) & venue(right) and left.get("publishedAt") and right.get("publishedAt")
                    and left["publishedAt"][:10] == right["publishedAt"][:10]
                    and "门店" in left["title"] + right["title"])
    if left["category"] != "collab" or right["category"] != "collab":
        return False
    if len(left_brands) < 2 or left_brands != right_brands:
        return False
    if left.get("campaignId") and right.get("campaignId"):
        return left["campaignId"] == right["campaignId"]
    if left.get("eventDate") and right.get("eventDate") and left["eventDate"] != right["eventDate"]:
        # Only join separate dates automatically when a shared product and explicit wave marker support it.
        marker = left.get("campaignMarker")
        if not marker or marker != right.get("campaignMarker") or not PHASE.search(left["title"] + " " + right["title"]):
            return False
        gap = abs((date.fromisoformat(left["eventDate"]) - date.fromisoformat(right["eventDate"])).days)
        return gap <= 45
    left_date = left.get("eventDate") or (left.get("publishedAt") or "")[:10]
    right_date = right.get("eventDate") or (right.get("publishedAt") or "")[:10]
    if not left_date or not right_date or abs((date.fromisoformat(left_date) - date.fromisoformat(right_date)).days) > 10:
        return False
    if left.get("campaignMarker") and left["campaignMarker"] == right.get("campaignMarker"):
        return True
    if left.get("eventDate") and left.get("eventDate") == right.get("eventDate"):
        return True
    # Require an exact pair and a tight date window. Never merge conflicting product markers.
    if left.get("campaignMarker") and right.get("campaignMarker"):
        return bool(re.search("圣诞", left.get("titleZh", left["title"])) and
                    re.search("圣诞", right.get("titleZh", right["title"])))
    gap = abs((date.fromisoformat(left_date) - date.fromisoformat(right_date)).days)
    if gap <= 1 and len(left_brands) == 2 and COLLAB.search(left["title"]) and COLLAB.search(right["title"]):
        return True
    a = title_bigrams(left["title"])
    b = title_bigrams(right["title"])
    return bool(a and b) and len(a & b) / len(a | b) >= 0.66


def citation(item):
    return {"sourceId": item["sourceId"], "name": item["sourceName"], "url": item["url"], "title": item["title"], "ingest": item.get("ingest", "automatic")}


def combine_reports(previous, incoming):
    result = dict(previous)
    if incoming["id"] != previous["id"]:
        result["mergedIds"] = list(dict.fromkeys([*previous.get("mergedIds", []), incoming["id"], *incoming.get("mergedIds", [])]))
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
    if incoming.get("sourceTags"):
        result["sourceTags"] = list(dict.fromkeys(previous.get("sourceTags", []) + incoming["sourceTags"]))
    if incoming.get("lastCheckedAt"):
        result["lastCheckedAt"] = max(previous.get("lastCheckedAt") or "", incoming["lastCheckedAt"])
    phases = [*previous.get("timeline", []), *incoming.get("timeline", [])]
    dated = [item for item in (previous, incoming) if item.get("eventDate")]
    if len(dated) == 2 and dated[0]["eventDate"] != dated[1]["eventDate"]:
        phases.extend({"date": item["eventDate"], "title": item.get("titleZh") or item["title"], "url": item["url"]} for item in dated)
    if phases:
        unique = {(phase["date"], phase["title"]): phase for phase in phases}
        result["timeline"] = sorted(unique.values(), key=lambda phase: (phase["date"], phase["title"]))
    if dated:
        result["eventDate"] = min(item["eventDate"] for item in dated)
    for key in ("publishedAt", "publishedOn", "eventDate", "endDate", "expectedOn", "announcedOn", "city", "regions", "campaignMarker", "campaignId",
                "acquisition", "variants", "quantity", "summaryZh", "titleZh", "imageUrl", "imageAlt", "imageLicense", "imageCredit"):
        if incoming.get(key) and not result.get(key):
            result[key] = incoming[key]
    return result
