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
