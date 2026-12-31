"""Offline checks for the profile card refresh."""
from unittest import TestCase, main, mock
from http.client import IncompleteRead
import re
import xml.etree.ElementTree as ET

import project_downloads as cards


class CardTests(TestCase):
    @staticmethod
    def card_links(page):
        return re.findall(
            r'<a href="https://github\.com/' + re.escape(cards.USER)
            + r'/([^"]+)"><img [^>]*src="\./assets/projects/([^"]+)\.svg"',
            (cards.ROOT / page).read_text(encoding="utf-8"),
        )

    def test_catalog_covers_every_tracked_project_in_order(self):
        links = self.card_links("PROJECTS.md")
        self.assertEqual(cards.PROJECTS[0], "clicknwin")
        self.assertEqual(len(set(cards.PROJECTS)), len(cards.PROJECTS))
        self.assertEqual(links, [(repo, repo.lower()) for repo in cards.PROJECTS])

    def test_profile_features_three_distinct_cards_from_catalog(self):
        featured = self.card_links("README.md")
        self.assertEqual(len(featured), 3)
        self.assertEqual(len(set(featured)), 3)
        self.assertTrue(set(featured) <= set(self.card_links("PROJECTS.md")))
        self.assertIn('href="./PROJECTS.md"', (cards.ROOT / "README.md").read_text(encoding="utf-8"))

    def test_partial_http_body_is_retried(self):
        with mock.patch.object(cards, "github", side_effect=[IncompleteRead(b"["), []]), \
             mock.patch.object(cards.time, "sleep") as sleep:
            self.assertIsNone(cards.downloads("project"))
            sleep.assert_called_once()

    def test_all_public_assets_once_but_no_drafts(self):
        item = {"state": "uploaded", "id": 12, "download_count": 8}
        series = [
            {"draft": True, "assets": [dict(item, id=1)]},
            {"draft": False, "assets": [item, dict(item, state="starter", id=3)]},
            {"draft": False, "prerelease": True, "assets": [item, dict(item, id=5)]},
        ]
        with mock.patch.object(cards, "github", return_value=series):
            self.assertEqual(cards.downloads("project"), 16)

    def test_release_and_asset_pagination(self):
        item = {"state": "uploaded", "download_count": 2}
        release = {"draft": False, "id": 8, "assets": [item] * 30}
        first = [{"draft": True}] * 99 + [release]
        assets = [dict(item, id=i) for i in range(100)]
        with mock.patch.object(cards, "github", side_effect=[first, assets, [dict(item, id=100)], []]) as api:
            self.assertEqual(cards.downloads("project"), 202)
            self.assertIn("/assets?per_page=100&page=2", api.call_args_list[2].args[0])
            self.assertIn("/releases?per_page=100&page=2", api.call_args_list[3].args[0])

    def test_empty_and_zero_are_distinct(self):
        with mock.patch.object(cards, "github", return_value=[]):
            self.assertIsNone(cards.downloads("project"))
        self.assertIn("View repository", cards.footer(None))
        self.assertIn(">0</tspan> downloads", cards.footer(0))
        self.assertIn(">1</tspan> download<", cards.footer(1))

    def test_cards_keep_their_art_and_stay_well_formed(self):
        for repo in cards.PROJECTS:
            svg = (cards.ROOT / "assets/projects" / (repo.lower() + ".svg")).read_text(encoding="utf-8")
            updated = cards.render(svg, 12345)
            self.assertEqual(updated.split(cards.START)[0], svg.split(cards.START)[0])
            self.assertIn("12,345", updated)
            self.assertEqual(updated, cards.render(updated, 12345))
            self.assertEqual(ET.fromstring(updated).get("viewBox"), "0 0 278 198")

    def test_api_failure_cannot_partially_replace_a_snapshot(self):
        with mock.patch.object(cards, "downloads", side_effect=[7, ValueError("unavailable")]), \
             mock.patch.object(cards.Path, "write_text") as write:
            with self.assertRaises(ValueError):
                cards.main()
            write.assert_not_called()


if __name__ == "__main__":
    main()
