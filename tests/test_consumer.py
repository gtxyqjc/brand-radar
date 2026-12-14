"""All synthetic subscription responses stay outside the Pages artifact."""
import unittest
from urllib.error import URLError

from scripts.collect import collect
from tests.test_collect import EMPTY, NOW, LATER, SOURCE


def rss(headline, slug, time=NOW):
    return (f'<rss><channel><item><title>{headline}</title><link>https://example.invalid/{slug}</link>'
            f'<pubDate>{time}</pubDate></item></channel></rss>').encode()


class ConsumerTests(unittest.TestCase):
    def test_recovers_missed_pages_after_failure_and_stops_at_previous_window(self):
        source = dict(SOURCE, pageLimit=5)
        previous = collect(EMPTY, [SOURCE], NOW, lambda *_: rss("New product", "first"), backfill_days=1)
        visited = []

        def delayed(src, _):
            visited.append(src["url"])
            if "paged=2" in src["url"]:
                raise URLError("temporarily unavailable")
            return rss("Second product launch", "next", LATER)

        broken = collect(previous, [source], LATER, delayed)
        self.assertEqual(len(broken["articles"]), 2)
        self.assertIn("pageWarning", broken["checks"]["fixture"])
        self.assertNotIn("newestPublishedAt", broken["checks"]["fixture"])
        visited.clear()

        def recovered(src, _):
            visited.append(src["url"])
            if "paged=2" in src["url"]:
                return rss("Coffee launch", "missed", NOW)
            if "paged=3" in src["url"]:
                return rss("Ancient launch", "past", "2026-09-02T00:00:00Z")
            return rss("Second product launch", "next", LATER)

        fixed = collect(broken, [source], LATER, recovered)
        self.assertEqual(len(fixed["articles"]), 3)
        self.assertEqual(len(visited), 3)
        visited.clear()
        repeat = collect(fixed, [source], LATER, recovered)
        self.assertEqual(len(visited), 1)
        self.assertEqual(len(repeat["articles"]), 3)
        self.assertNotIn("pageWarning", repeat["checks"]["fixture"])

    def test_unseen_pair_and_preview_use_generic_rules(self):
        source = {k: v for k, v in SOURCE.items() if k != "brandId"}
        feed = rss("喜茶×乐高联动限定杯套，预计12月16日上线", "future")
        item, = collect(EMPTY, [source], NOW, lambda *_: feed)["articles"]
        self.assertEqual(set(item["brandIds"]), {"coffee-11", "toys-04"})
        self.assertEqual(set(item["industryIds"]), {"coffee", "toys"})
        self.assertTrue({"limited", "collab", "preview"}.issubset(item["newsTypes"]))
        self.assertIsNone(item["eventDate"])
        self.assertEqual(item["expectedOn"], "2026-12-16")

    def test_a_shared_reference_does_not_merge_distinct_campaigns(self):
        source = dict(SOURCE, status="verified_link")
        reviews = [dict(title="测试联名", category="collab", campaignId=other, brandIds=["coffee-01", other],
                        summaryZh="仅测试", review=dict(date="2026-12-08", basis="仅测试"),
                        references=[dict(sourceId="fixture", shared=True, title="仅测试", url="https://example.invalid/list")])
                   for other in ("ip-01", "toys-04")]
        for now in [NOW, LATER]:
            result = collect(EMPTY if now == NOW else result, [source], now, editorial=reviews)
            self.assertEqual(len(result["articles"]), 2)
            self.assertEqual(result["checks"], {})
            self.assertEqual(len({a["id"] for a in result["articles"]}), 2)

    def test_reviewed_notes_do_not_seed_a_missing_article(self):
        result = collect(EMPTY, [], NOW, details={"https://example.invalid/not-in-feed": {"titleZh": "仅测试"}})
        self.assertEqual(result, EMPTY)
