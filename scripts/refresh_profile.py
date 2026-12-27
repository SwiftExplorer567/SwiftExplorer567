#!/usr/bin/env python3
"""Refresh the native Markdown profile, keeping last good data on errors."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
LOGIN = "SwiftExplorer567"
LASTFM = "hasanjws"
LASTFM_URL = "https://lastfm-card-api.vercel.app/?format=json"
PROFILE_URL = "https://www.last.fm/user/HasanJWS"
GITHUB_URL = "https://api.github.com"


def request_json(url: str) -> dict:
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "SwiftExplorer567-profile-readme"}
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        if response.headers.get_content_type() != "application/json":
            raise ValueError("Unexpected response type")
        raw = response.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024:
        raise ValueError("Response too large")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Unexpected JSON structure")
    return result


def safe_js_string(value: str, limit: int = 160) -> str:
    """Return a JavaScript literal for metadata inside a fenced code block."""
    if not isinstance(value, str):
        raise ValueError("Expected text")
    value = "".join(" " if unicodedata.category(c) in {"Cc", "Cf", "Cs"} else c for c in value)
    value = " ".join(value.split())
    if not value:
        raise ValueError("Empty text")
    value = value[: limit - 1] + "…" if len(value) > limit else value
    return json.dumps(value, ensure_ascii=False).replace("<", chr(92) + "u003c").replace(">", chr(92) + "u003e")


def listening_block(data: dict) -> str:
    username = data.get("username")
    if not isinstance(username, str) or username.lower() != LASTFM:
        raise ValueError("Incorrect Last.fm profile")
    if "track" not in data:
        raise ValueError("Missing track")
    track = data["track"]
    if track is None:
        listen = "  latestListen: null,"
    elif isinstance(track, dict):
        title = safe_js_string(track.get("title"))
        artist = safe_js_string(track.get("artist"), 120)
        listen = f"  latestListen: {{\n    track: {title},\n    artist: {artist},\n  }},"
    else:
        raise ValueError("Incorrect track format")
    fence = chr(96) * 3
    return (
        fence + 'javascript\n'
        'const developer = {\n'
        '  handle: "HasanJWS",\n'
        '  building: "V0 Visualizer",\n'
        '  interests: ["Music tech", "Browser tools", "Self-hosting"],\n'
        + listen + '\n};\n' + fence
    )


def get_count(data: dict, key: str) -> int:
    count = data.get(key)
    if type(count) is not int or count < 0:
        raise ValueError("Invalid public metric")
    return count


def search_count(kind: str) -> int:
    query = urllib.parse.urlencode({"q": f"author:{LOGIN} is:{kind}", "per_page": 1})
    data = request_json(f"{GITHUB_URL}/search/issues?{query}")
    if data.get("incomplete_results") is not False:
        raise ValueError("Incomplete GitHub search")
    return get_count(data, "total_count")


def activity_block() -> str:
    repos = get_count(request_json(f"{GITHUB_URL}/users/{LOGIN}"), "public_repos")
    prs = search_count("pr")
    issues = search_count("issue")
    return (
        '<table width="100%">\n'
        '  <tr>\n'
        '    <th width="33%" align="center">Public repositories</th>\n'
        '    <th width="33%" align="center">Pull requests</th>\n'
        '    <th width="34%" align="center">Issues opened</th>\n'
        '  </tr>\n'
        '  <tr>\n'
        f'    <td align="center"><strong>{repos:,}</strong></td>\n'
        f'    <td align="center"><strong>{prs:,}</strong></td>\n'
        f'    <td align="center"><strong>{issues:,}</strong></td>\n'
        '  </tr>\n'
        '</table>'
    )


def replace_block(readme: str, name: str, block: str) -> str:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    if readme.count(start) != 1 or readme.count(end) != 1:
        raise ValueError(f"Invalid {name} markers")
    left, remaining = readme.split(start)
    previous, right = remaining.split(end)
    indentation = previous.rsplit("\n", 1)[-1]
    if indentation.strip():
        raise ValueError(f"Invalid {name} end marker placement")
    return f"{left}{start}\n{block}\n{indentation}{end}{right}"


def validate(readme: str) -> None:
    for name in ("listening", "activity"):
        replace_block(readme, name, "test")
    fence = chr(96) * 3
    outside_code = re.sub(r"(?ms)^" + fence + r"[^\n]*\n.*?^" + fence + r"[ \t]*$", "", readme)
    if re.search(r"<\s*(?:img|picture|svg)\b|!\[[^\]]*\]\(", outside_code, re.IGNORECASE):
        raise ValueError("Profile must remain native Markdown without image cards")


def refresh(readme: str) -> tuple[str, int]:
    validate(readme)
    successes = 0
    for name, get_block in (
        ("listening", lambda: listening_block(request_json(LASTFM_URL))),
        ("activity", activity_block),
    ):
        try:
            block = get_block()
            readme = replace_block(readme, name, block)
            successes += 1
        except (OSError, ValueError, TypeError) as err:
            print(f"::warning::{name} refresh failed ({type(err).__name__}); preserving last valid data.")
    validate(readme)
    return readme, successes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate markers without network or writes")
    args = parser.parse_args()
    original = README.read_text(encoding="utf-8")
    validate(original)
    if args.check:
        return 0
    updated, successes = refresh(original)
    if updated != original:
        README.write_text(updated, encoding="utf-8")
        print("Updated the native profile README.")
    else:
        print("No changes to publish.")
    return 0 if successes else 1


if __name__ == "__main__":
    sys.exit(main())
