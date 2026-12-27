import unittest
from contextlib import redirect_stdout
from io import StringIO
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

    def test_native_markdown(self):
        validate(README.read_text(encoding="utf-8"))
        self.assertIn("+--[ HASANJWS ]", README.read_text(encoding="utf-8"))
        self.assertRaises(ValueError, validate, self.original + "\n![image](foo.svg)")
        self.assertRaises(ValueError, validate, self.original + "\n<img src=\"foo.svg\">")
        self.assertRaises(ValueError, validate, self.original + "\n<picture></picture>")

    def test_safe_metadata(self):
        fence = chr(96) * 3
        title = '<img src=x> @other\n' + fence + '\n **bad** [x](url) | "quote"'
        output = listening_block({"username":"HASANJWS","track":{"title":title,"artist":"A & B","nowPlaying":True}})
        self.assertIn("|  > <img src=x> @other", output)
        self.assertIn("|    A & B", output)
        self.assertIn("+--[ HASANJWS ]", output)
        self.assertIn("LAST.FM / LAST PLAYED", output)
        self.assertNotIn("Now playing", output)
        self.assertEqual(sum(line.startswith(fence) for line in output.splitlines()), 2)
        validate(replace_block(self.original, "listening", output))

    def test_long_track_wraps(self):
        output = listening_block({"username":"hasanjws","track":{"title":"X" * 150,"artist":"A" * 110}})
        self.assertTrue(all(len(line) <= 40 for line in output.splitlines()))
        self.assertTrue(all(line.startswith("|") for line in output.splitlines()[7:-2]))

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

    def test_native_code_block_roundtrip(self):
        original = README.read_text(encoding="utf-8")
        track = {"username":"hasanjws","track":{"title":"A <song>","artist":"An artist"}}
        updated = replace_block(original, "listening", listening_block(track))
        self.assertIn("\n<!-- listening:end -->", updated)
        self.assertIn("|  > A <song>", updated)
        self.assertIn("|    An artist", updated)
        self.assertIn("## 02 / Other projects", updated)
        validate(updated)
        self.assertEqual(updated, replace_block(updated, "listening", listening_block(track)))

    def test_public_activity(self):
        with patch("scripts.refresh_profile.request_json",side_effect=[
            {"public_repos":21},{"total_count":72,"incomplete_results":False},
            {"total_count":45,"incomplete_results":False}
        ]):
            rendered = activity_block()
            self.assertIn("**21**", rendered)
            self.assertIn("**72**", rendered)
            self.assertIn("**45**", rendered)
        with patch("scripts.refresh_profile.request_json",return_value={"total_count":100,"incomplete_results":True}):
            with self.assertRaises(ValueError):
                search_count("pr")
        with self.assertRaises(ValueError):
            get_count({"public_repos":True},"public_repos")

    def test_partial_provider_failure(self):
        with patch("scripts.refresh_profile.request_json",side_effect=OSError("down")), patch("scripts.refresh_profile.activity_block",return_value="| public activity replacement |"):
            with redirect_stdout(StringIO()):
                updated,successes=refresh(self.original)
            self.assertEqual(successes,1)
            self.assertIn("Sample track",updated)
            self.assertIn("public activity replacement",updated)
        with patch("scripts.refresh_profile.request_json",side_effect=OSError("down")), patch("scripts.refresh_profile.activity_block",side_effect=ValueError("incomplete")):
            with redirect_stdout(StringIO()):
                updated,successes=refresh(self.original)
            self.assertEqual(successes,0)
            self.assertEqual(updated,self.original)


if __name__ == "__main__":
    unittest.main()
