#!/usr/bin/env python3
"""Sync Spotify, Apple Podcasts, and YouTube player IDs into Jekyll episode posts.

Zero external dependencies (Python 3 stdlib only) and zero secrets required:
- Apple Podcasts: public iTunes Lookup API (+ Apple Podcasts web page fallback)
- YouTube:        public channel Atom feed
- Spotify:        public show embed page (__NEXT_DATA__)
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

SPOTIFY_SHOW_ID = "4ax4pKjk6P2GvPgXvJ3n85"
APPLE_PODCAST_ID = "1518914711"
APPLE_COUNTRY = "tw"
YOUTUBE_CHANNEL_ID = "UCbXarAHFM1wKgc3IKyZvSKQ"

PLATFORMS = ("spotify", "apple", "youtube")

ID_PATTERNS = {
    "spotify": re.compile(r"^[A-Za-z0-9]{22}$"),
    "apple": re.compile(r"^\d{8,16}$"),
    "youtube": re.compile(r"^[A-Za-z0-9_-]{11}$"),
}

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache",
}

FRONT_MATTER_RE = re.compile(r"^(---\r?\n)(.*?)(\r?\n---(?:\r?\n|$))", re.S)
PLAYER_BLOCK_RE = re.compile(r"^(player:[ \t]*\r?\n)((?:[ \t]+[^\r\n]*\r?\n?)*)", re.M)
EP_CODE_RE = re.compile(r"^\s*(EP|SP)\s*0*(\d+(?:\.\d+)?)(?:\b|[^\d.])", re.I)


@dataclass
class EpisodePost:
    path: Path
    title: str
    episode: Optional[str]
    guid: Optional[str]
    player: Dict[str, str]

    @property
    def missing_platforms(self) -> List[str]:
        return [k for k in PLATFORMS if k in self.player and not self.player[k]]


@dataclass
class Candidate:
    platform: str
    item_id: str
    title: str
    guid: Optional[str] = None


def unquote_yaml_scalar(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        return val[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if val.lower() in ("null", "~"):
        return ""
    return val


def parse_episode_post(path: Path) -> Optional[EpisodePost]:
    text = path.read_text(encoding="utf-8")
    fm_match = FRONT_MATTER_RE.match(text)
    if not fm_match:
        return None
    fm = fm_match.group(2)

    layout_match = re.search(r"^layout:[ \t]*(.+?)[ \t]*$", fm, re.M)
    if not layout_match or unquote_yaml_scalar(layout_match.group(1)) != "episode":
        return None

    title_match = re.search(r"^title:[ \t]*(.+?)[ \t]*$", fm, re.M)
    title = unquote_yaml_scalar(title_match.group(1)) if title_match else ""

    ep_match = re.search(r"^episode:[ \t]*([^#\r\n]+)", fm, re.M)
    episode = unquote_yaml_scalar(ep_match.group(1)) if ep_match else None
    if episode == "":
        episode = None

    guid_match = re.search(r"^guid:[ \t]*([^#\r\n]+)", fm, re.M)
    guid = unquote_yaml_scalar(guid_match.group(1)) if guid_match else None
    if not guid and episode:
        guid = f"GUID-{episode}"

    player: Dict[str, str] = {}
    player_match = PLAYER_BLOCK_RE.search(fm)
    if player_match:
        block = player_match.group(2)
        for key in PLATFORMS:
            km = re.search(rf"^[ \t]+{key}:[ \t]*([^\r\n]*)$", block, re.M)
            if km:
                player[key] = unquote_yaml_scalar(km.group(1))

    return EpisodePost(
        path=path,
        title=title,
        episode=episode,
        guid=guid,
        player=player,
    )


def find_pending_posts(posts_dir: Path) -> List[EpisodePost]:
    pending: List[EpisodePost] = []
    for path in sorted(posts_dir.glob("*.md")):
        post = parse_episode_post(path)
        if post and post.missing_platforms:
            pending.append(post)
    return pending


def update_player_ids(path: Path, updates: Dict[str, str]) -> bool:
    """Surgically update only the matched keys inside the front matter player: block."""
    if not updates:
        return False

    text = path.read_text(encoding="utf-8")
    fm_match = FRONT_MATTER_RE.match(text)
    if not fm_match:
        raise ValueError(f"Missing YAML front matter in {path}")

    prefix, fm, suffix = fm_match.group(1), fm_match.group(2), fm_match.group(3)
    rest = text[fm_match.end() :]

    player_match = PLAYER_BLOCK_RE.search(fm)
    if not player_match:
        raise ValueError(f"Missing player: block in {path}")

    block = player_match.group(2)
    new_block = block
    changed = False

    for key, value in updates.items():
        if key not in ID_PATTERNS or not ID_PATTERNS[key].match(value):
            raise ValueError(f"Invalid {key} ID format: {value!r}")

        line_re = re.compile(rf"^([ \t]+{key}:)[ \t]*([^\r\n]*)(\r?)$", re.M)

        def _replace(m: re.Match[str]) -> str:
            nonlocal changed
            current = unquote_yaml_scalar(m.group(2))
            if current:
                # Never overwrite an already-populated ID.
                return m.group(0)
            changed = True
            return f"{m.group(1)} {value}{m.group(3)}"

        new_block = line_re.sub(_replace, new_block, count=1)

    if not changed:
        return False

    new_fm = fm[: player_match.start(2)] + new_block + fm[player_match.end(2) :]
    new_text = prefix + new_fm + suffix + rest
    path.write_text(new_text, encoding="utf-8")
    return True


def normalize_title(text: str) -> str:
    cleaned = html.unescape(text or "")
    cleaned = unicodedata.normalize("NFKC", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.casefold()


def extract_ep_code(title: str, episode: Optional[str] = None) -> Optional[Tuple[str, str]]:
    m = EP_CODE_RE.match(unicodedata.normalize("NFKC", title or ""))
    if m:
        return (m.group(1).upper(), m.group(2))
    if episode:
        ep = episode.strip()
        if re.match(r"^\d+(?:\.\d+)?$", ep):
            return ("EP", ep.lstrip("0") or "0")
    return None


def match_candidate(post: EpisodePost, candidates: Iterable[Candidate]) -> Optional[Candidate]:
    cand_list = list(candidates)
    if not cand_list:
        return None

    # 1. Exact GUID match (Apple Podcasts provides episodeGuid).
    if post.guid:
        target_guid = post.guid.strip().casefold()
        for c in cand_list:
            if c.guid and c.guid.strip().casefold() == target_guid:
                return c

    # 2. Exact normalized title match.
    post_norm = normalize_title(post.title)
    if post_norm:
        for c in cand_list:
            if normalize_title(c.title) == post_norm:
                return c

        # 3. Prefix match (handles YouTube's 100-char title truncation).
        for c in cand_list:
            cand_norm = normalize_title(c.title)
            if len(cand_norm) >= 25 and (
                post_norm.startswith(cand_norm) or cand_norm.startswith(post_norm)
            ):
                return c

    # 4. Unambiguous episode code prefix match (e.g., EP274 / SP9).
    post_code = extract_ep_code(post.title, post.episode)
    if post_code:
        code_matches = [c for c in cand_list if extract_ep_code(c.title) == post_code]
        if len(code_matches) == 1:
            return code_matches[0]

    return None


def http_get(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_apple_lookup_candidates() -> List[Candidate]:
    url = (
        f"https://itunes.apple.com/lookup?id={APPLE_PODCAST_ID}"
        f"&media=podcast&entity=podcastEpisode&limit=20&country={APPLE_COUNTRY}"
    )
    data = json.loads(http_get(url))
    out: List[Candidate] = []
    for item in data.get("results", []):
        if item.get("wrapperType") != "podcastEpisode":
            continue
        track_id = str(item.get("trackId") or "").strip()
        if not ID_PATTERNS["apple"].match(track_id):
            continue
        out.append(
            Candidate(
                platform="apple",
                item_id=track_id,
                title=str(item.get("trackName") or ""),
                guid=str(item.get("episodeGuid") or "") or None,
            )
        )
    return out


def fetch_apple_web_candidates() -> List[Candidate]:
    """Fallback scraper for Apple Podcasts web page when iTunes Lookup API lags."""
    url = f"https://podcasts.apple.com/{APPLE_COUNTRY}/podcast/id{APPLE_PODCAST_ID}"
    page_html = http_get(url)
    m = re.search(
        r'<script[^>]*id="serialized-server-data"[^>]*>(.*?)</script>',
        page_html,
        re.S,
    )
    if not m:
        return []

    data = json.loads(m.group(1))
    seen: Dict[str, Candidate] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            title = node.get("title") or node.get("name")
            cand_id = None
            for url_key in ("url", "episodeUrl", "websiteUrl", "shareUrl"):
                u = node.get(url_key)
                if isinstance(u, str):
                    im = re.search(r"[?&]i=(\d{8,16})\b", u)
                    if im:
                        cand_id = im.group(1)
                        break
            if not cand_id:
                raw_id = str(node.get("id") or "").strip()
                if ID_PATTERNS["apple"].match(raw_id) and raw_id != APPLE_PODCAST_ID:
                    cand_id = raw_id

            if cand_id and isinstance(title, str) and title.strip():
                seen.setdefault(
                    cand_id,
                    Candidate(platform="apple", item_id=cand_id, title=title.strip()),
                )

            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return list(seen.values())


def fetch_youtube_candidates() -> List[Candidate]:
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={YOUTUBE_CHANNEL_ID}"
    xml_text = http_get(url)
    root = ET.fromstring(xml_text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
    }
    out: List[Candidate] = []
    for entry in root.findall("atom:entry", ns):
        vid = (entry.findtext("yt:videoId", default="", namespaces=ns) or "").strip()
        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
        if ID_PATTERNS["youtube"].match(vid) and title:
            out.append(Candidate(platform="youtube", item_id=vid, title=title))
    return out


def fetch_spotify_candidates() -> List[Candidate]:
    url = f"https://open.spotify.com/embed/show/{SPOTIFY_SHOW_ID}"
    page_html = http_get(url)
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        page_html,
        re.S,
    )
    if not m:
        return []

    data = json.loads(m.group(1))
    seen: Dict[str, Candidate] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            node_type = node.get("type")
            uri = str(node.get("uri") or "")
            raw_id = str(node.get("id") or "").strip()
            if not raw_id and uri.startswith("spotify:episode:"):
                raw_id = uri.split(":")[-1].strip()
            title = node.get("title") or node.get("name")
            if (
                (node_type == "episode" or uri.startswith("spotify:episode:"))
                and ID_PATTERNS["spotify"].match(raw_id)
                and isinstance(title, str)
                and title.strip()
            ):
                seen.setdefault(
                    raw_id,
                    Candidate(platform="spotify", item_id=raw_id, title=title.strip()),
                )
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return list(seen.values())


def fetch_platform(platform: str) -> List[Candidate]:
    try:
        if platform == "spotify":
            return fetch_spotify_candidates()
        if platform == "apple":
            return fetch_apple_lookup_candidates()
        if platform == "youtube":
            return fetch_youtube_candidates()
    except (urllib.error.URLError, TimeoutError, ValueError, ET.ParseError) as exc:
        print(f"  [warn] Failed fetching {platform}: {exc}", file=sys.stderr)
        return []
    raise ValueError(f"Unknown platform: {platform}")


def write_github_output(path: Optional[str], values: Dict[str, str]) -> None:
    if not path:
        return
    with open(path, "a", encoding="utf-8") as fh:
        for k, v in values.items():
            fh.write(f"{k}={v}\n")


def run_verify(file_path: Path) -> int:
    post = parse_episode_post(file_path)
    if not post:
        print(f"Error: {file_path} is not a valid episode post.", file=sys.stderr)
        return 1

    print(f"Verifying live fetchers against {post.path}:")
    print(f"  title: {post.title}")
    print(f"  guid:  {post.guid}")

    ok = True
    for platform in PLATFORMS:
        expected = post.player.get(platform, "")
        cands = fetch_platform(platform)
        match = match_candidate(post, cands)
        if platform == "apple" and not match:
            print("  [apple] not in iTunes Lookup, trying web fallback...")
            try:
                match = match_candidate(post, fetch_apple_web_candidates())
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                print(f"  [warn] Failed fetching apple web fallback: {exc}", file=sys.stderr)
        actual = match.item_id if match else None
        status = "MATCH" if (expected and actual == expected) else "MISMATCH"
        if not expected:
            status = "FOUND" if actual else "NOT_FOUND"
        if status == "MISMATCH":
            ok = False
        print(f"  [{platform:7s}] {status:9s} expected={expected!r} fetched={actual!r} (candidates={len(cands)})")

    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--posts-dir", type=Path, default=Path("_posts"))
    parser.add_argument(
        "--check",
        action="store_true",
        help="Only check whether any episode posts have empty player fields.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Fetch and print matches without editing files.")
    parser.add_argument("--verify-file", type=Path, help="Verify live fetchers against an existing episode post.")
    parser.add_argument("--wait-minutes", type=float, default=0.0, help="Minutes to sleep before the first check.")
    parser.add_argument("--poll-interval-minutes", type=float, default=10.0, help="Minutes between poll attempts.")
    parser.add_argument(
        "--max-poll-minutes",
        type=float,
        default=0.0,
        help="Max minutes to keep polling after the first check (0 = single attempt).",
    )
    parser.add_argument(
        "--github-output",
        default=os.environ.get("GITHUB_OUTPUT"),
        help="Optional GITHUB_OUTPUT file path for workflow outputs.",
    )
    args = parser.parse_args()

    if args.verify_file:
        return run_verify(args.verify_file)

    pending = find_pending_posts(args.posts_dir)
    if args.check:
        print(f"Pending episodes with empty player fields: {len(pending)}")
        for p in pending:
            print(f"  - {p.path}: missing {', '.join(p.missing_platforms)}")
        write_github_output(
            args.github_output,
            {
                "has_pending": "true" if pending else "false",
                "pending_count": str(len(pending)),
            },
        )
        return 0

    if not pending:
        print("No episodes with empty player fields. Nothing to do.")
        write_github_output(args.github_output, {"updated_count": "0"})
        return 0

    print(f"Found {len(pending)} episode(s) with empty player fields:")
    for p in pending:
        print(f"  - {p.path} ({p.title}): missing {', '.join(p.missing_platforms)}")

    if args.wait_minutes > 0 and not args.dry_run:
        wait_secs = int(round(args.wait_minutes * 60))
        print(f"Waiting {args.wait_minutes:g} minute(s) for platforms to ingest podcast.xml...", flush=True)
        time.sleep(wait_secs)

    # Track discovered IDs per file across polling attempts.
    found: Dict[Path, Dict[str, str]] = {p.path: {} for p in pending}
    poll_start = time.monotonic()
    max_poll_secs = max(0.0, args.max_poll_minutes * 60.0)
    interval_secs = max(1.0, args.poll_interval_minutes * 60.0)
    attempt = 0

    while True:
        attempt += 1
        needed_platforms = {
            plat
            for p in pending
            for plat in p.missing_platforms
            if plat not in found[p.path]
        }
        if not needed_platforms:
            break

        elapsed_min = (time.monotonic() - poll_start) / 60.0
        print(
            f"\n[Attempt {attempt}, +{elapsed_min:.1f}m] Querying: {', '.join(sorted(needed_platforms))}",
            flush=True,
        )

        candidates_by_platform: Dict[str, List[Candidate]] = {}
        for plat in sorted(needed_platforms):
            cands = fetch_platform(plat)
            candidates_by_platform[plat] = cands
            print(f"  {plat}: fetched {len(cands)} candidate(s)", flush=True)

        apple_web_cands: Optional[List[Candidate]] = None

        for p in pending:
            for plat in p.missing_platforms:
                if plat in found[p.path]:
                    continue
                match = match_candidate(p, candidates_by_platform.get(plat, []))
                if plat == "apple" and not match:
                    if apple_web_cands is None:
                        try:
                            apple_web_cands = fetch_apple_web_candidates()
                            print(f"  apple (web fallback): fetched {len(apple_web_cands)} candidate(s)", flush=True)
                        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                            print(f"  [warn] Failed fetching apple web fallback: {exc}", file=sys.stderr)
                            apple_web_cands = []
                    match = match_candidate(p, apple_web_cands)

                if match:
                    found[p.path][plat] = match.item_id
                    print(f"  Matched {p.path.name} [{plat}] -> {match.item_id} ({match.title})", flush=True)

        remaining = [
            (p.path.name, [plat for plat in p.missing_platforms if plat not in found[p.path]])
            for p in pending
        ]
        remaining = [(name, plats) for name, plats in remaining if plats]
        if not remaining:
            print("\nAll missing player IDs found!", flush=True)
            break

        if args.dry_run or (time.monotonic() - poll_start) >= max_poll_secs:
            print("\nStopping poll; still missing:", remaining, flush=True)
            break

        sleep_for = min(interval_secs, max(1.0, max_poll_secs - (time.monotonic() - poll_start)))
        print(f"Still waiting on {remaining}; sleeping {sleep_for / 60.0:.1f} minute(s)...", flush=True)
        time.sleep(sleep_for)

    updated_files: List[str] = []
    for p in pending:
        updates = found[p.path]
        if not updates:
            continue
        if args.dry_run:
            print(f"[dry-run] Would update {p.path}: {updates}")
            updated_files.append(str(p.path))
        else:
            if update_player_ids(p.path, updates):
                print(f"Updated {p.path}: {updates}")
                updated_files.append(str(p.path))

    write_github_output(
        args.github_output,
        {
            "updated_count": str(len(updated_files)),
            "updated_files": " ".join(updated_files),
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
