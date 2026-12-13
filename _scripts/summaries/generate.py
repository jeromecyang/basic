#!/usr/bin/env python3
"""
Generate episode summaries directly from MP3 audio via the Gemini REST API
(Option A: zero third-party Python dependencies).

Daily batch usage:
  # Check overall progress and see the next 5 episodes in queue
  python3 _scripts/summaries/generate.py --status

  # Preview the next 5 episodes without calling the API
  python3 _scripts/summaries/generate.py --next 5 --dry-run

  # Generate the next 5 unsummarized episodes (newest first by default)
  python3 _scripts/summaries/generate.py --next 5

  # Generate specific episode(s) (e.g., when publishing a new episode)
  python3 _scripts/summaries/generate.py ep275

  # Regenerate an existing summary with an extra hint
  python3 _scripts/summaries/generate.py ep270 --force --preset travelogue --hint "多著墨宗教背景"

Requires:
  export GEMINI_API_KEY="your-key-here"
"""

import argparse
import glob
import json
import os
import re
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.request

# Import shared repo/YAML/validation helpers from prepare.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare  # noqa: E402

GEMINI_API_BASE = "https://generativelanguage.googleapis.com"
SUMMARIES_DIR = os.path.join(prepare.REPO_ROOT, "_summaries")


def build_ssl_context():
    ctx = ssl.create_default_context()
    return ctx


def list_all_episodes(order: str = "newest"):
    """Return list of dicts for all layout: episode posts sorted by date."""
    episodes = []
    for path in glob.glob(os.path.join(prepare.REPO_ROOT, "_posts", "*.md")):
        base = os.path.basename(path)
        m_name = re.match(r"^(\d{4}-\d{2}-\d{2})-(.+)\.md$", base)
        if not m_name:
            continue
        date_str, slug = m_name.group(1), m_name.group(2)
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        m_fm = re.match(r"^---\n(.*?)\n---", raw, re.S)
        if not m_fm:
            continue
        fm_text = m_fm.group(1)
        if not re.search(r"^layout:\s*episode\s*$", fm_text, re.M):
            continue
        tm = re.search(r"^title:\s*(.+)$", fm_text, re.M)
        title = tm.group(1).strip().strip("\"'") if tm else slug
        dm = re.search(r"^duration:\s*['\"]?([0-9:]+)['\"]?", fm_text, re.M)
        duration = dm.group(1) if dm else ""
        has_summary = os.path.exists(os.path.join(SUMMARIES_DIR, f"{slug}.md"))
        episodes.append(
            {
                "slug": slug,
                "date": date_str,
                "path": path,
                "title": title,
                "duration": duration,
                "has_summary": has_summary,
            }
        )
    episodes.sort(key=lambda e: (e["date"], e["slug"]), reverse=(order == "newest"))
    return episodes


def load_exemplar_body(rel_path):
    if not rel_path:
        return ""
    full_path = os.path.join(prepare.REPO_ROOT, rel_path)
    if not os.path.exists(full_path):
        return ""
    with open(full_path, "r", encoding="utf-8") as f:
        raw = f.read()
    m = re.match(r"^---\n(?:(.*?)\n)?---\n(.*)$", raw, re.S)
    return m.group(2).strip() if m else raw.strip()


def build_prompt_for_episode(slug: str, config: dict, hints: dict, loc_map: dict, cli_preset=None, cli_hint=None):
    post_path, fm, intro = prepare.parse_post(slug)
    minutes = prepare.parse_duration_minutes(fm.get("duration"))
    length_rule = prepare.pick_length_rule(minutes, config["length_rules"])
    ep_hints = hints.get(slug) or {}

    has_guests = bool(fm.get("guests"))
    preset_name = cli_preset or ep_hints.get("preset") or ("guest" if has_guests else "explainer")
    preset = config["presets"][preset_name]

    target_chars = ep_hints.get("target_chars") or length_rule["target_chars"]
    sections = ep_hints.get("sections") or length_rule["sections"]
    tone = ep_hints.get("tone") or preset["tone"]
    extra_parts = [p for p in [ep_hints.get("extra"), cli_hint] if p]
    extra = "\n".join(extra_parts)

    guest_bios = prepare.load_guest_bios(fm.get("guests"))
    loc_lines = []
    for lid in fm.get("locations") or []:
        info = loc_map.get(lid)
        if info:
            loc_lines.append(f"- {info['zh-tw']} ({info['en']})")
        else:
            loc_lines.append(f"- {lid}")

    timeline_lines = []
    for item in fm.get("timeline") or []:
        timeline_lines.append(f"- ({item.get('time', '')}) {item.get('text', '')}")

    parts = [
        "請根據附檔的 Podcast 節目音訊，以及下方提供的權威節目資訊，撰寫本集的「內容摘要」。",
        "",
        "## 本集生成參數",
        f"- 節目時長：{fm.get('duration', '?')}（約 {minutes:.0f} 分鐘，{length_rule['label']}）",
        f"- 目標字數：{target_chars}（中文字數為主）",
        f"- 建議段落數：{sections}",
        f"- 節目類型預設：{preset_name}（{preset['description']}）",
        f"- 敘事視角：{preset['pov']}",
        f"- 語氣風格：{tone}",
    ]
    if extra:
        parts.extend(["- 本集額外指示：", extra])

    parts.extend(
        [
            "",
            "## 節目權威參考資訊（請以此校正人名、地名與專有名詞拼寫）",
            f"- 標題：{fm.get('title', '')}",
        ]
    )
    if fm.get("excerpt"):
        parts.append(f"- 簡介：{fm.get('excerpt')}")
    if fm.get("tags"):
        parts.append(f"- 標籤：{', '.join(fm.get('tags'))}")
    if loc_lines:
        parts.extend(["", "### 相關地點", *loc_lines])
    if guest_bios:
        parts.extend(["", "### 本集來賓"])
        for g in guest_bios:
            sub = f"（{g['subtitle']}）" if g["subtitle"] else ""
            parts.append(f"- {g['title']}{sub}：{g['bio']}")
    if intro:
        parts.extend(["", "### 節目開場介紹", intro])
    if timeline_lines:
        parts.extend(["", "### 本集重點時間軸（供架構與名詞參考，輸出時勿保留時間戳記）", *timeline_lines])

    exemplar_body = load_exemplar_body(preset.get("exemplar"))
    if exemplar_body:
        parts.extend(
            [
                "",
                "## 風格範例（請參考其語氣、段落節奏、繁體中文用字與 Markdown 排版；內容請完全依據本集音訊）",
                exemplar_body,
            ]
        )

    parts.extend(
        [
            "",
            "## 輸出要求",
            "- 直接輸出摘要內文（以 `### ` 標題或簡短導言開頭），**不要**輸出 YAML front matter (`---`)、`# 內容摘要` 標題、免責聲明或 Markdown 程式碼區塊圍欄（```）。",
            "- 全文使用繁體中文（台灣慣用語），嚴禁簡體字。",
        ]
    )

    meta = {
        "slug": slug,
        "post_path": post_path,
        "filepath": (fm.get("filepath") or "").strip(),
        "duration": fm.get("duration", "?"),
        "preset": preset_name,
        "target_chars": target_chars,
        "sections": sections,
        "title": fm.get("title", slug),
    }
    return "\n".join(parts), meta


def http_request(url: str, method: str = "GET", headers=None, data=None, timeout: int = 300):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    ctx = build_ssl_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            body = resp.read()
            return resp.status, dict(resp.headers.items()), body
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {method} {url}: {err_body[:500]}") from e


def obtain_mp3(filepath: str, config: dict, local_audio_dir: str, tmpdir: str, slug: str) -> str:
    if not filepath:
        raise RuntimeError(f"{slug}: missing `filepath` in post front matter")

    if local_audio_dir:
        candidate = os.path.join(os.path.expanduser(local_audio_dir), filepath.lstrip("/"))
        if os.path.exists(candidate):
            return candidate

    base_url = config["transcript"].get("audio_base_url", "https://jeromecyang.github.io/").rstrip("/")
    mp3_url = f"{base_url}/{filepath.lstrip('/')}"
    dst = os.path.join(tmpdir, f"{slug}.mp3")
    last_err = None
    for attempt in range(1, 4):
        try:
            ctx = build_ssl_context()
            req = urllib.request.Request(mp3_url, headers={"User-Agent": "travelwok-summary-gen/1.0"})
            with urllib.request.urlopen(req, timeout=120, context=ctx) as resp, open(dst, "wb") as out:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            return dst
        except Exception as e:
            last_err = e
            if attempt < 3:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to download MP3 {mp3_url}: {last_err}")


def gemini_upload_file(api_key: str, mp3_path: str, display_name: str):
    file_size = os.path.getsize(mp3_path)
    start_url = f"{GEMINI_API_BASE}/upload/v1beta/files"
    start_headers = {
        "x-goog-api-key": api_key,
        "X-Goog-Upload-Protocol": "resumable",
        "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Length": str(file_size),
        "X-Goog-Upload-Header-Content-Type": "audio/mpeg",
        "Content-Type": "application/json",
    }
    start_body = json.dumps({"file": {"display_name": display_name}}).encode("utf-8")
    _, resp_headers, _ = http_request(start_url, method="POST", headers=start_headers, data=start_body, timeout=60)

    upload_url = None
    for k, v in resp_headers.items():
        if k.lower() == "x-goog-upload-url":
            upload_url = v
            break
    if not upload_url:
        raise RuntimeError("Gemini Files API did not return x-goog-upload-url header")

    with open(mp3_path, "rb") as f:
        audio_bytes = f.read()

    upload_headers = {
        "Content-Length": str(file_size),
        "X-Goog-Upload-Offset": "0",
        "X-Goog-Upload-Command": "upload, finalize",
    }
    _, _, resp_body = http_request(upload_url, method="POST", headers=upload_headers, data=audio_bytes, timeout=300)
    payload = json.loads(resp_body.decode("utf-8"))
    file_info = payload.get("file", payload)
    file_name = file_info["name"]
    file_uri = file_info["uri"]
    state = file_info.get("state", "ACTIVE")

    # Wait for processing to reach ACTIVE
    deadline = time.time() + 180
    while state == "PROCESSING":
        if time.time() > deadline:
            raise RuntimeError(f"Timed out waiting for Gemini file {file_name} to become ACTIVE")
        time.sleep(3)
        _, _, status_body = http_request(
            f"{GEMINI_API_BASE}/v1beta/{file_name}",
            method="GET",
            headers={"x-goog-api-key": api_key},
            timeout=30,
        )
        info = json.loads(status_body.decode("utf-8"))
        state = info.get("state", "ACTIVE")
        file_uri = info.get("uri", file_uri)
    if state != "ACTIVE":
        raise RuntimeError(f"Gemini uploaded file {file_name} entered unexpected state: {state}")
    return file_name, file_uri


def gemini_delete_file(api_key: str, file_name: str):
    try:
        http_request(
            f"{GEMINI_API_BASE}/v1beta/{file_name}",
            method="DELETE",
            headers={"x-goog-api-key": api_key},
            timeout=30,
        )
    except Exception:
        pass


def gemini_generate_summary(api_key: str, model: str, system_prompt: str, user_prompt: str, file_uri: str, temperature: float, max_tokens: int) -> str:
    url = f"{GEMINI_API_BASE}/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"fileData": {"mimeType": "audio/mpeg", "fileUri": file_uri}},
                    {"text": user_prompt},
                ],
            }
        ],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    last_err = None
    for attempt in range(1, 3):
        try:
            _, _, resp_body = http_request(url, method="POST", headers=headers, data=data, timeout=300)
            res = json.loads(resp_body.decode("utf-8"))
            candidates = res.get("candidates") or []
            if not candidates:
                raise RuntimeError(f"Empty candidates from Gemini: {json.dumps(res, ensure_ascii=False)[:400]}")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                raise RuntimeError(f"Empty text from Gemini: {json.dumps(candidates[0], ensure_ascii=False)[:400]}")
            return text
        except RuntimeError as e:
            last_err = e
            msg = str(e)
            if attempt == 1 and ("HTTP 429" in msg or "HTTP 503" in msg or "HTTP 500" in msg):
                print("  Transient API error, waiting 20s before retrying once...", file=sys.stderr, flush=True)
                time.sleep(20)
                continue
            raise
    raise last_err


def clean_model_output(text: str) -> str:
    body = text.strip()
    # Strip accidental surrounding markdown code fence
    m_fence = re.match(r"^```(?:markdown|md)?\n(.*)\n```$", body, re.S)
    if m_fence:
        body = m_fence.group(1).strip()
    # Strip accidental YAML front matter
    m_fm = re.match(r"^---\n(?:.*?\n)?---\n(.*)$", body, re.S)
    if m_fm:
        body = m_fm.group(1).strip()
    # Strip accidental leading `# 內容摘要` / disclaimer blockquote
    body = re.sub(r"^#\s*內容摘要\s*\n+", "", body)
    body = re.sub(r"^>\s*以下節目內容摘要[^\n]*\n+", "", body)
    return body.strip()


def print_status(order: str, batch_size: int):
    episodes = list_all_episodes(order=order)
    done = [e for e in episodes if e["has_summary"]]
    todo = [e for e in episodes if not e["has_summary"]]
    print(f"Summary progress: {len(done)} / {len(episodes)} completed ({len(todo)} remaining)")
    if todo:
        print(f"\nNext {min(batch_size, len(todo))} in queue (order={order}):")
        for e in todo[:batch_size]:
            print(f"  {e['slug']:6s}  {e['date']}  {e['duration']:7s}  {e['title'][:60]}")


def main():
    config = prepare.load_yaml_file(prepare.CONFIG_PATH)
    hints = prepare.load_yaml_file(prepare.HINTS_PATH)
    gem_cfg = config.get("gemini") or {}

    parser = argparse.ArgumentParser(description="Generate episode summaries via Gemini API (direct MP3 audio).")
    parser.add_argument("slugs", nargs="*", help="Specific episode slugs to generate (e.g. ep275)")
    parser.add_argument("--next", type=int, nargs="?", const=int(gem_cfg.get("default_batch_size", 5)), help="Auto-pick next N unsummarized episodes")
    parser.add_argument("--order", choices=["newest", "oldest"], default=gem_cfg.get("default_order", "newest"), help="Queue order for --next / --status")
    parser.add_argument("--status", action="store_true", help="Show overall progress and next episodes in queue")
    parser.add_argument("--dry-run", action="store_true", help="Show selected episodes and settings without calling Gemini API")
    parser.add_argument("--force", action="store_true", help="Overwrite existing _summaries/<slug>.md")
    parser.add_argument("--model", default=gem_cfg.get("model", "gemini-3.5-flash-lite"), help="Gemini model ID")
    parser.add_argument("--preset", choices=["explainer", "travelogue", "guest"], help="Override preset for all slugs in this run")
    parser.add_argument("--hint", help="Extra one-off hint for all slugs in this run")
    parser.add_argument("--local-audio-dir", default=gem_cfg.get("local_audio_dir"), help="Optional local folder containing travel-wok-files-*")
    args = parser.parse_args()

    if args.status:
        print_status(args.order, args.next or int(gem_cfg.get("default_batch_size", 5)))
        return

    target_slugs = list(args.slugs)
    if args.next is not None:
        episodes = list_all_episodes(order=args.order)
        todo = [e["slug"] for e in episodes if not e["has_summary"]]
        target_slugs.extend(todo[: args.next])

    if not target_slugs:
        parser.print_help()
        print("\nTip: run `--status` to see progress, or `--next 5` to summarize the next 5 episodes.")
        sys.exit(1)

    with open(prepare.STYLE_PATH, "r", encoding="utf-8") as f:
        system_prompt = f.read().strip()
    loc_map = prepare.load_locations_map()

    if args.dry_run:
        print(f"Dry run (model={args.model}, order={args.order}):")
        for slug in target_slugs:
            _, meta = build_prompt_for_episode(slug, config, hints, loc_map, cli_preset=args.preset, cli_hint=args.hint)
            exists = os.path.exists(os.path.join(SUMMARIES_DIR, f"{slug}.md"))
            flag = " [EXISTS - skip unless --force]" if exists and not args.force else ""
            print(
                f"  {slug:6s}  dur={meta['duration']:7s}  preset={meta['preset']:10s}  "
                f"target={meta['target_chars']:14s}  mp3={meta['filepath']}{flag}"
            )
        return

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set.", file=sys.stderr)
        print('Run: export GEMINI_API_KEY="your-key-here" (or add it to ~/.zshrc)', file=sys.stderr)
        sys.exit(1)

    os.makedirs(SUMMARIES_DIR, exist_ok=True)
    delay = float(gem_cfg.get("delay_seconds", 5))
    temperature = float(gem_cfg.get("temperature", 0.4))
    max_tokens = int(gem_cfg.get("max_output_tokens", 8192))

    succeeded = []
    failed = []
    processed = 0

    for slug in target_slugs:
        out_path = os.path.join(SUMMARIES_DIR, f"{slug}.md")
        if os.path.exists(out_path) and not args.force:
            print(f"[{slug}] already exists at _summaries/{slug}.md (use --force to regenerate); skipping.")
            continue

        if processed > 0 and delay > 0:
            time.sleep(delay)

        t0 = time.time()
        user_prompt, meta = build_prompt_for_episode(
            slug, config, hints, loc_map, cli_preset=args.preset, cli_hint=args.hint
        )
        print(
            f"[{slug}] dur={meta['duration']} preset={meta['preset']} target={meta['target_chars']} ...",
            flush=True,
        )

        remote_file_name = None
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                print(f"  1/3 Fetching MP3 ({meta['filepath']}) ...", flush=True)
                mp3_path = obtain_mp3(meta["filepath"], config, args.local_audio_dir, tmpdir, slug)
                mb = os.path.getsize(mp3_path) / (1024 * 1024)
                print(f"  2/3 Uploading {mb:.1f} MB to Gemini Files API ...", flush=True)
                remote_file_name, file_uri = gemini_upload_file(api_key, mp3_path, f"{slug}.mp3")
                print(f"  3/3 Generating summary with {args.model} ...", flush=True)
                raw_text = gemini_generate_summary(
                    api_key, args.model, system_prompt, user_prompt, file_uri, temperature, max_tokens
                )

            cleaned = clean_model_output(raw_text)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write("---\n---\n" + cleaned + "\n")

            elapsed = time.time() - t0
            ok, v_lines = prepare.validate_summary(slug, config, hints)
            print(f"  Saved _summaries/{slug}.md in {elapsed:.1f}s")
            for ln in v_lines:
                print(f"  {ln}")
            succeeded.append(slug)
            processed += 1
        except Exception as e:
            print(f"  FAILED [{slug}]: {e}", file=sys.stderr)
            failed.append((slug, str(e)))
            # Stop early on quota/rate-limit errors so we don't hammer the API
            if "HTTP 429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                print("  Hit Gemini API rate/quota limit; stopping batch cleanly. Run again later to resume.", file=sys.stderr)
                break
        finally:
            if remote_file_name:
                gemini_delete_file(api_key, remote_file_name)

    print("\n--- Batch complete ---")
    print(f"Succeeded: {len(succeeded)} ({', '.join(succeeded) if succeeded else 'none'})")
    if failed:
        print(f"Failed:    {len(failed)} ({', '.join(s for s, _ in failed)})")
    print_status(args.order, int(gem_cfg.get("default_batch_size", 5)))
    sys.exit(0 if not failed else 1)


if __name__ == "__main__":
    main()
