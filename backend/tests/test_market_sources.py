from datetime import datetime
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from desk.market_sources import _MANIFEST, load_sources


class MarketSourceTests(unittest.TestCase):
    def test_publication_cutoffs_in_utc_and_india(self):
        for stamp, roles in (
            ("2026-10-30T15:30:00+05:30", set()),
            ("2026-10-30T18:29:59+00:00", {"filing"}),
            ("2026-12-02T09:34:20+00:00", {"filing"}),
            ("2026-12-02T09:34:21+00:00", {"filing", "news"}),
            ("2026-12-04T15:30:00+05:30", {"filing", "news"}),
            ("2026-12-04T23:59:59+05:30", {"filing", "news", "event"}),
        ):
            with self.subTest(stamp=stamp):
                result = load_sources(datetime.fromisoformat(stamp))
                self.assertEqual(set(result), {"filing", "news", "event"})
                self.assertEqual({key for key, record in result.items() if record}, roles)
        with self.assertRaisesRegex(ValueError, "time zone"):
            load_sources(datetime(2026, 12, 10))

    def test_replay_citations_and_returned_copies(self):
        cutoff = datetime.fromisoformat("2026-12-10T15:30:00+05:30")
        sources = load_sources(cutoff)
        self.assertEqual(len({item["document_id"] for item in sources.values()}), 3)
        for item in sources.values():
            self.assertEqual(item["sha256"], sha256(item["text"].encode()).hexdigest())
            self.assertNotEqual(item["document_sha256"], item["sha256"])
        self.assertEqual(sources["filing"]["page"], 2)
        self.assertTrue(sources["filing"]["url"].endswith(".pdf#page=2"))
        self.assertEqual(sources["news"]["trust_tier"], "secondary")
        self.assertNotIn(sources["news"]["interpretation"], sources["news"]["text"])
        self.assertEqual(sources["event"]["source_type"], "RBI_POLICY")
        sources["event"]["text"] = "edited"
        self.assertNotEqual(load_sources(cutoff)["event"]["text"], "edited")

    def test_rejects_modified_text_spoofed_link_and_early_date(self):
        cutoff = datetime.fromisoformat("2026-12-10T15:30:00+05:30")
        for field, value in (
            ("text", "A different rate decision"),
            ("url", "https://www.rbi.org.in.example.org/"),
            ("published_at", "2026-12-04T00:00:00+05:30"),
        ):
            with self.subTest(field=field):
                manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
                manifest["event"][field] = value
                with patch("desk.market_sources._MANIFEST") as source:
                    source.read_text.return_value = json.dumps(manifest)
                    with self.assertRaises(ValueError):
                        load_sources(cutoff)
