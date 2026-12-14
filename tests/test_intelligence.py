import unittest

from scripts.intelligence import combine_reports, explicit_event_date, same_campaign
from scripts.translate import protected_segments, translate_snapshot


class IntelligenceTests(unittest.TestCase):
    def test_day_needs_a_release_context(self):
        self.assertIsNone(explicit_event_date("报道日期 2026-12-09。"))
        self.assertIsNone(explicit_event_date("系列于 12 月 9 日起全国门店上新。"))
        self.assertEqual(explicit_event_date("系列于 12 月 9 日起全国门店上新。", "2026-12-09"), "2026-12-09")
        self.assertIsNone(explicit_event_date("系列 2026年12月9日开售；活动 2026年12月10日开幕。"))

    def test_shared_campaign_keeps_both_reports_and_stable_identity(self):
        base = dict(category="collab", brandId="a", brandIds=["a", "b"], id="stable", campaignMarker="宠物斗篷",
                    title="两品牌推出宠物斗篷", url="https://example.test/a", sourceId="one", sourceName="甲",
                    eventDate="2026-12-09", ingest="automatic")
        second = dict(base, brandId="b", brandIds=["b", "a"], id="other", title="宠物斗篷季节企划",
                      url="https://example.test/b", sourceId="two", sourceName="乙", ingest="editorial")
        self.assertTrue(same_campaign(base, second))
        self.assertFalse(same_campaign(base, dict(second, eventDate="2026-12-10")))
        merged = combine_reports(base, second)
        self.assertEqual(merged["id"], "stable")
        self.assertEqual(len(merged["references"]), 2)
        self.assertEqual(merged["ingest"], "automatic")
        wave = dict(second, title="两品牌宠物斗篷第二弹", eventDate="2026-12-12")
        self.assertTrue(same_campaign(base, wave))
        self.assertEqual([phase["date"] for phase in combine_reports(base, wave)["timeline"]], ["2026-12-09", "2026-12-12"])

    def test_local_translation_protects_glossary_and_persists_title(self):
        title = "M Stand and Barbour launch a cape"
        translated = protected_segments(title, ["Barbour", "M Stand"], lambda text: "推出斗篷" if "cape" in text else "与")
        self.assertIn("M Stand", translated)
        self.assertIn("Barbour", translated)
        data = {"articles": [{"title": title, "id": "source-title"}]}
        translate = lambda text: "与" if text == "and" else "推出斗篷"
        self.assertEqual(translate_snapshot(data, translate, ["M Stand", "Barbour"]), 1)
        self.assertEqual(translate_snapshot(data, translate, ["M Stand", "Barbour"]), 0)
        self.assertEqual(data["articles"][0]["title"], title)
