import copy
import unittest
from urllib.error import URLError

from scripts.collect import canonical, collect, items_from_feed, publication_date

NOW = "2026-12-09T01:00:00Z"
LATER = "2026-12-09T02:00:00Z"
EMPTY = {"schemaVersion": 1, "lastSuccessfulCheckAt": None, "articles": [], "checks": {}}
SOURCE = {
    "id": "fixture", "brandId": "fixture-brand", "name": "Test only",
    "url": "https://example.invalid/feed", "allowedHosts": ["example.invalid"],
    "status": "verified_auto", "format": "rss", "verifiedAt": "2026-06-01",
    "verificationEvidence": "Test fixture",
}
FEED = b"""<rss><channel>
<item><title>Fixture launches a new product</title><link>https://example.invalid/article?utm_source=R</link></item>
<item><title>Fixture launches a new product</title><link>https://example.invalid/article#part</link></item>
<item><title>Company earnings</title><link>https://example.invalid/earnings</link></item>
<item><title>Fixture exhibition</title><link>https://other.invalid/exhibition</link></item>
</channel></rss>"""


class CollectorTests(unittest.TestCase):
    def test_ingestion_deduplicates_and_keeps_unknown_publication_date(self):
        result = collect(EMPTY, [SOURCE], NOW, lambda *_: FEED)
        (article,) = result["articles"]
        self.assertEqual(article["url"], "https://example.invalid/article")
        self.assertEqual(article["category"], "launch")
        self.assertIsNone(article["publishedAt"])
        self.assertIsNone(article["eventDate"])
        self.assertEqual(result["lastSuccessfulCheckAt"], NOW)
        self.assertEqual(collect(result, [SOURCE], LATER, lambda *_: FEED)["articles"][0]["firstSeenAt"], NOW)

    def test_media_matches_multiple_brands_and_omits_unrelated_news(self):
        source = {key: value for key, value in SOURCE.items() if key != "brandId"}
        source["kind"] = "media"
        feed = """<rss><channel>
        <item><title>优衣库与三丽鸥推出联名</title><link>https://example.invalid/collab</link></item>
        <item><title>Seattle team launches a new kit</title><link>https://example.invalid/unrelated</link></item>
        <item><title>Applebees launches a menu</title><link>https://example.invalid/boundary</link></item>
        </channel></rss>"""
        (article,) = items_from_feed(feed.encode(), source, NOW)
        self.assertEqual(set(article["brandIds"]), {"fashion-01", "ip-01"})
        self.assertEqual(article["sourceKind"], "media")
        self.assertEqual(article["category"], "collab")

    def test_html_metadata_uses_published_and_only_matching_article_links(self):
        source = dict(SOURCE, format="html", linkPattern=r"/press/")
        html = """<script type="application/ld+json">{"@type":"NewsArticle",
        "headline":"Fixture exhibition", "url":"/press/a", "datePublished":"2026-12-09T01:00:00Z"}</script>
        <a href="/press/a">Fixture exhibition</a><a href="/billing">Fixture launches a product</a>"""
        (article,) = items_from_feed(html.encode(), source, NOW)
        self.assertEqual(article["url"], "https://example.invalid/press/a")
        self.assertEqual(article["publishedAt"], NOW)

    def test_backfill_preserves_previous_items_and_keeps_feed_unknown_dates(self):
        old = FEED.replace(b"</title><link>", b"</title><pubDate>2026-10-01T01:00:00Z</pubDate><link>")
        prior = collect(EMPTY, [SOURCE], NOW, lambda *_: old)
        refreshed = FEED.replace(b"/article", b"/new")
        initial = collect(EMPTY, [SOURCE], LATER, lambda *_: old, backfill_days=30)
        self.assertEqual(initial["articles"], [])
        result = collect(prior, [SOURCE], LATER, lambda *_: refreshed, backfill_days=30)
        self.assertEqual(len(result["articles"]), 2)
        self.assertIsNone(result["articles"][0]["publishedAt"])

    def test_failure_retains_archive_and_isolates_sources(self):
        previous = collect(EMPTY, [SOURCE], NOW, lambda *_: FEED)
        original = copy.deepcopy(previous)

        def download(source, _pause):
            if source["id"] == "fixture":
                raise URLError("offline")
            return FEED.replace(b"/article", b"/other-article")

        second = dict(SOURCE, id="second")
        result = collect(previous, [SOURCE, second], LATER, download)
        self.assertEqual(previous, original)
        self.assertEqual(len(result["articles"]), 2)
        self.assertEqual(result["checks"]["fixture"]["lastSuccessAt"], NOW)
        self.assertEqual(result["checks"]["fixture"]["status"], "error")
        self.assertEqual(result["checks"]["second"]["status"], "success")

    def test_empty_feed_does_not_replace_successful_snapshot(self):
        prior = collect(EMPTY, [SOURCE], NOW, lambda *_: FEED)
        result = collect(prior, [SOURCE], LATER, lambda *_: b"<rss><channel/></rss>")
        self.assertEqual(result["articles"], prior["articles"])
        self.assertEqual(result["lastSuccessfulCheckAt"], NOW)
        self.assertEqual(result["checks"]["fixture"]["status"], "error")

    def test_disabled_or_unverified_source_never_downloads(self):
        def fail(*_):
            self.fail("unverified source was accessed")
        self.assertEqual(collect(EMPTY, [dict(SOURCE, status="unavailable")], NOW, fail), EMPTY)
        with self.assertRaises(ValueError):
            collect(EMPTY, [dict(SOURCE, verifiedAt=None)], NOW, fail)

    def test_atom_uses_published_and_never_substitutes_updated(self):
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom">
        <entry><title>Fixture collaboration</title><link href="/launch"/>
        <updated>2026-12-09T01:00:00Z</updated></entry></feed>"""
        (item,) = items_from_feed(atom, SOURCE, NOW)
        self.assertIsNone(item["publishedAt"])
        self.assertEqual(item["url"], "https://example.invalid/launch")
        self.assertEqual(publication_date("Wed, 09 Dec 2026 09:00:00 +0800"), NOW)

    def test_rejects_untrusted_links_and_entity_declarations(self):
        self.assertIsNone(canonical("https://example.invalid@other.invalid/item", ["example.invalid"]))
        self.assertIsNone(canonical("https://example.invalid:444/item", ["example.invalid"]))
        with self.assertRaises(ValueError):
            items_from_feed(b"<!DOCTYPE rss [<!ENTITY z 'data'>]><rss/>", SOURCE, NOW)

    def test_non_matching_feed_can_be_checked_without_erasing_history(self):
        prior = collect(EMPTY, [SOURCE], NOW, lambda *_: FEED)
        unrelated = b"<rss><channel><item><title>Earnings</title><link>https://example.invalid/earnings</link></item></channel></rss>"
        result = collect(prior, [SOURCE], LATER, lambda *_: unrelated)
        self.assertEqual(result["lastSuccessfulCheckAt"], LATER)
        self.assertEqual(result["articles"], prior["articles"])
