"""Shared consumer taxonomy plus conservative metadata enrichment."""
import json
from pathlib import Path
import re

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config/consumer-preferences.json").read_text())
INDUSTRIES = {
    "coffee": r"咖啡|茶饮|奶茶|拿铁|抹茶", "toys": r"潮玩|盲盒|手办|搪胶|玩具收藏",
    "fashion": r"服饰|球鞋|鞋履|鞋款|穿搭|外套|格纹|斗篷",
    "shopping": r"生活方式|商场|购物中心|商业体|百货|家居|购物节",
    "food": r"餐饮|汉堡|炸鸡|甜品|时令菜单",
    "pets": r"宠物|寵物|萌宠|狗狗|小狗|犬用|猫咪",
    "ip": r"动漫|动画角色|游戏角色|\b[IPip]{2}\s*联动",
    "beauty": r"美妆|香氛|香水|彩妆", "tech": r"手机壳|数码|耳机|无人机",
}
TYPE_RULES = {
    "collab": r"联名|聯名|联动|聯動|合作推出|共同推出|携手推出|\bcollab\w*\b|×",
    "limited": r"限定|限量|周边|周邊|专属赠品|礼赠|\blimited.edition\b",
    "launch": r"发售|開售|开售|上新|上市|新品|发布|發布|上架|推出|\blaunch\w*\b",
    "preview": r"预告|預告|即将|将于|先导|开启预约|开放预约|预售|預售|coming soon|teaser",
    "offer": r"优惠|優惠|满减|滿減|买赠|买一送一|券包|折扣|买.{0,6}送|会员福利|促销",
    "popup": r"快闪|快閃|展览|展覽|限时空间|期間限定店|pop[ -]up|exhibition",
    "store": r"门店活动|主题门店|门店上新|首店|焕新开业|开出.{0,20}门店|新店开业|到店活动|旗舰店|店内活动",
    "corporate": r"财报|融资|營收|营收|股价|收购完成|季度业绩|投资者关系|\bearnings\b|\bfunding\b",
    "general": r"操作系统更新|系统更新|测试版|固件更新|\bfirmware\b|\b(?:iOS|macOS|Android)\b.{0,24}(?:update|beta|RC)",
}
LABELS = {
    label: kind
    for kind, labels in {
        "collab": ["品牌联名", "跨界联名", "联名"],
        "ip-collab": ["IP 联名", "IP联名", "IP联动"],
        "limited": ["品牌周边", "限定周边"], "launch": ["新品", "新品发售"],
        "preview": ["发售预告"], "offer": ["优惠活动"],
        "popup": ["快闪", "快闪活动", "快闪展览"], "store": ["门店活动"],
    }.items()
    for label in labels
}


def classify(item, catalog):
    title = item.get("titleZh") or item["title"]
    context = " ".join([title, item["title"], item.get("summaryZh") or "", *(ref["title"] for ref in item.get("references", []))])
    known = {brand["id"]: brand for brand in catalog}
    brands = [known[id] for id in item.get("brandIds", [item["brandId"]]) if id in known]
    industries = {
        CONFIG["brandIndustries"][brand["category_id"]] for brand in brands
        if brand["category_id"] in CONFIG["brandIndustries"]
    }
    industries.update(key for key, pattern in INDUSTRIES.items() if re.search(pattern, context, re.I))
    types = {key for key, pattern in TYPE_RULES.items() if re.search(pattern, context, re.I)}
    types.update(LABELS[tag] for tag in item.get("sourceTags", []) if tag in LABELS)
    if item.get("category") in {"collab", "limited", "launch"}:
        types.add(item["category"])
    if item.get("category") == "event" and not ({"popup", "store"} & types):
        types.add("popup")
    if "collab" in types and "ip" in industries:
        types.add("ip-collab")
    if item.get("priority") == "archive" and "corporate" not in types:
        types.add("general")
    if item.get("expectedOn"):
        types.add("preview")
    if not types:
        types.add("general")
    return dict(item,
                industryIds=[entry["id"] for entry in CONFIG["industries"] if entry["id"] in industries],
                newsTypes=[entry["id"] for entry in CONFIG["types"] if entry["id"] in types])
