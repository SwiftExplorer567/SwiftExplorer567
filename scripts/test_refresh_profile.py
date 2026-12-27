import unittest
from unittest.mock import patch
from scripts.refresh_profile import (
    README, activity_block, get_count, listening_block,
    refresh, replace_block, search_count, validate
)

FIXTURE = """# Test profile

<!-- listening:start -->
> **Latest listen** — **Sample track** · Artist
<!-- listening:end -->

<!-- activity:start -->
| Public repositories | Pull requests | Issues opened |
| :---: | :---: | :---: |
| 21 | 72 | 45 |
<!-- activity:end -->

## Selected projects
- Project
"""


class TestProfileRefresh(unittest.TestCase):
    def setUp(self):
        self.original = FIXTURE

    def test_only_local_images(self):
        validate(README.read_text(encoding="utf-8"))
        validate(self.original + '\n<img src="assets/icons/react.svg" alt="HasanJWS">')
        self.assertRaises(ValueError, validate, self.original + '\n<img src="https://example.com/card.svg">')
        self.assertRaises(ValueError, validate, self.original + '\n<img src="assets/missing.svg">')
        validate(self.original + '\n<img src="assets/cards/observer-dark.gif" alt="Observer">')
        self.assertRaises(ValueError, validate, self.original + '\n<img src="https://example.com/card.gif">')
        self.assertRaises(ValueError, validate, self.original + "\n![image](foo.svg)")
        self.assertRaises(ValueError, validate, self.original + "\n<img src=\"foo.svg\">")

    def test_safe_metadata(self):
        output = listening_block({"username":"HASANJWS","track":{"title":"<img src=x> @other\n **bad** [x](url) |", "artist":"A & B","nowPlaying":True}})
        self.assertNotIn("<img", output)
        self.assertNotIn("@other", output)
        self.assertNotIn("[x](url)", output)
        self.assertIn("&lt;img", output)
        self.assertIn("A &amp; B", output)
        self.assertNotIn("Now playing", output)

    def test_no_recent_tracks(self):
        self.assertIn("No recent tracks", listening_block({"username":"hasanjws","track":None}))
        for invalid in ({}, {"username":"other","track":None}, {"username":"hasanjws"}, {"username":"hasanjws","track":{"title":"","artist":"A"}}):
            with self.assertRaises(ValueError):
                listening_block(invalid)

    def test_sections_and_preserving_other_content(self):
        updated=replace_block(self.original,"listening","> latest")
        self.assertIn("> latest",updated)
        self.assertIn("## Selected projects", updated)
        self.assertIn("| 21 | 72 | 45 |", updated)
        with self.assertRaises(ValueError):
            replace_block(self.original + "\n<!-- listening:start -->","listening","> invalid")

    def test_public_activity(self):
        with patch("scripts.refresh_profile.request_json",side_effect=[
            {"public_repos":21},{"total_count":72,"incomplete_results":False},
            {"total_count":45,"incomplete_results":False}
        ]):
            self.assertIn("21 public repositories · 72 pull requests · 45 issues opened", activity_block())
        with patch("scripts.refresh_profile.request_json",return_value={"total_count":100,"incomplete_results":True}):
            with self.assertRaises(ValueError):
                search_count("pr")
        with self.assertRaises(ValueError):
            get_count({"public_repos":True},"public_repos")

    def test_partial_provider_failure(self):
        with patch("scripts.refresh_profile.request_json",side_effect=OSError("down")), patch("scripts.refresh_profile.activity_block",return_value="| public activity replacement |"):
            updated,successes=refresh(self.original)
            self.assertEqual(successes,1)
            self.assertIn("Sample track",updated)
            self.assertIn("public activity replacement",updated)
        with patch("scripts.refresh_profile.request_json",side_effect=OSError("down")), patch("scripts.refresh_profile.activity_block",side_effect=ValueError("incomplete")):
            updated,successes=refresh(self.original)
            self.assertEqual(successes,0)
            self.assertEqual(updated,self.original)


if __name__ == "__main__":
    unittest.main()
