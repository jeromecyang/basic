#!/usr/bin/env python3
"""
Fetch & cache YouTube transcripts, assemble grounded episode context bundles,
and validate generated summaries for Travel Wok (旅行熱炒店).

Usage:
  # Fetch transcripts + build prompt bundles for specific episodes
  python3 _scripts/summaries/prepare.py ep190 ep266 ep272 ep264 ep256

  # Build bundles only (using already-cached transcripts)
  python3 _scripts/summaries/prepare.py --no-fetch ep190

  # Validate generated summaries in _summaries/
  python3 _scripts/summaries/prepare.py --validate ep190 ep266 ep272 ep264 ep256
"""

import argparse
import csv
import glob
import html
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT_DIR = os.path.join(REPO_ROOT, "_scripts", "summaries")
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.yml")
HINTS_PATH = os.path.join(SCRIPT_DIR, "hints.yml")
STYLE_PATH = os.path.join(SCRIPT_DIR, "style.md")
LOCATIONS_CSV = os.path.join(REPO_ROOT, "_data", "locations.csv")

# Unambiguous high-frequency Simplified Chinese characters (verified against existing zh-Hant-TW posts)
SC_CHECK_CHARS = set(
    "国发这为与经过进还对时说会来点实电长门开问关间车东马鸟鱼风龙齐"
    "书买云亚产亲亿仅从仓仪们价众优伟传伤伦伪体佣侦侧侨俭债倾储儿"
    "兑党兰兴养兽写军农净凑凤凭凯击凿刘则刚创删剂剑剥剧务动励劲劳"
    "势医汇华单卖卫历厉厕厢厨县变叙叠叶吓吗呛响唤乔喷吨咛视听讲译"
    "语读谈课调谅谢谨谱识记访设许论评词试诗话诞诚误请诺诸谁资费贺"
    "贼贾贿赂赋赌赏赐赔赖赚赛赞赠赢赶趋跃践踪躯辑输辞辩运违连适选"
    "逊递遗遥邻郑邮酿释鉴针钉钮钱钻铁铃钩银铜铭铬链销锁锋错锡锦键"
    "锯镇镜闭闰闲闷闸闹闻阀阁阅阐队阳阴阵阶际陆陈险随隐难雏页顶项"
    "顺须顽顾顿颁颂预领颇颈频颗题额颜愿颠类飘飞饥饭饮饰饱饲饵饶饺"
    "饼饿馆驱驳驴驶驻驼驾驿验骑骗骚骤鬓鱼鲁鲜鲤鲸鳄鸡鸣鸭鸿鹅鹊鹤"
    "鹰麦黄龄龟"
)

# Common Mainland China phrasing to flag as soft warnings
CN_TERMS = ["视频", "信息", "软件", "网络", "质量", "计划", "项目", "社区", "博客", "粉丝", "公交", "地铁站", "出租车", "酒店"]


def load_yaml_text(text: str):
    """Parse YAML via PyYAML if available, otherwise fall back to macOS built-in Ruby."""
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except ImportError:
        pass
    cmd = [
        "ruby",
        "-ryaml",
        "-rjson",
        "-rdate",
        "-e",
        "s = STDIN.read; obj = begin; YAML.safe_load(s, permitted_classes: [Date, Time]); rescue ArgumentError; YAML.safe_load(s, [Date, Time]); end; puts JSON.generate(obj)",
    ]
    res = subprocess.run(cmd, input=text, text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"YAML parse failed: {res.stderr.strip()}")
    return json.loads(res.stdout)


def load_yaml_file(path: str):
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = load_yaml_text(f.read())
    return data if data is not None else {}


def parse_post(slug: str):
    matches = glob.glob(os.path.join(REPO_ROOT, "_posts", f"*-{slug}.md"))
    if not matches:
        raise FileNotFoundError(f"No post found in _posts/ for slug '{slug}'")
    path = matches[0]
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"Invalid front matter in {path}")
    fm = load_yaml_text(m.group(1)) or {}
    body = m.group(2)
    intro = body.split("<!-- web-only -->")[0].strip()
    return path, fm, intro


def parse_duration_minutes(duration_str) -> float:
    if not duration_str:
        return 40.0
    parts = [int(p) for p in str(duration_str).strip().split(":") if p.isdigit()]
    if len(parts) == 3:
        return parts[0] * 60 + parts[1] + parts[2] / 60.0
    if len(parts) == 2:
        return parts[0] + parts[1] / 60.0
    return 40.0


def load_locations_map():
    loc_map = {}
    if not os.path.exists(LOCATIONS_CSV):
        return loc_map
    with open(LOCATIONS_CSV, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            loc_id = (row.get("location") or "").strip()
            if loc_id:
                loc_map[loc_id] = {
                    "zh-tw": (row.get("zh-tw") or "").strip(),
                    "en": (row.get("en") or "").strip(),
                }
    return loc_map


def load_guest_bios(guest_slugs):
    bios = []
    for g in guest_slugs or []:
        gpath = os.path.join(REPO_ROOT, "_guests", f"{g}.md")
        if not os.path.exists(gpath):
            bios.append({"slug": g, "title": g, "subtitle": "", "bio": ""})
            continue
        with open(gpath, "r", encoding="utf-8") as f:
            raw = f.read()
        m = re.match(r"^---\n(.*?)\n---\n?(.*)$", raw, re.S)
        if m:
            gfm = load_yaml_text(m.group(1)) or {}
            bio = m.group(2).strip()
        else:
            gfm, bio = {}, raw.strip()
        bios.append(
            {
                "slug": g,
                "title": gfm.get("title", g),
                "subtitle": gfm.get("subtitle", ""),
                "bio": bio,
            }
        )
    return bios


def clean_vtt(vtt_text: str) -> str:
    """Convert YouTube VTT captions into clean deduplicated plain text."""
    lines = []
    for raw_line in vtt_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        if "-->" in line:
            continue
        if re.match(r"^\d+$", line):
            continue
        # Remove inline VTT tags like <00:01:02.345>, <c>, </c>
        line = re.sub(r"<[^>]+>", "", line)
        line = html.unescape(line).strip()
        if not line:
            continue
        # Deduplicate rolling captions: skip if identical to previous line or prefix-overlapped
        if lines and line == lines[-1]:
            continue
        if lines and line.startswith(lines[-1]) and len(line) > len(lines[-1]):
            lines[-1] = line
            continue
        if lines and lines[-1].endswith(line):
            continue
        lines.append(line)
    # Join into readable paragraphs (every ~12 caption segments)
    paragraphs = []
    chunk = []
    for ln in lines:
        chunk.append(ln)
        if len(chunk) >= 12:
            paragraphs.append(" ".join(chunk))
            chunk = []
    if chunk:
        paragraphs.append(" ".join(chunk))
    return "\n\n".join(paragraphs)


def fetch_youtube_transcript(slug: str, yt_id: str, langs: list, cache_dir: str, force: bool = False):
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{slug}.txt")
    if os.path.exists(cache_path) and not force:
        with open(cache_path, "r", encoding="utf-8") as f:
            return cache_path, f.read(), True

    yt_dlp = shutil.which("yt-dlp") or "/opt/homebrew/bin/yt-dlp"
    if not yt_dlp or not os.path.exists(yt_dlp):
        raise RuntimeError("yt-dlp not found. Install via `brew install yt-dlp`.")

    lang_arg = ",".join(langs)
    url = f"https://www.youtube.com/watch?v={yt_id}"

    with tempfile.TemporaryDirectory() as tmpdir:
        out_tpl = os.path.join(tmpdir, f"{slug}.%(ext)s")
        cmd = [
            yt_dlp,
            "--skip-download",
            "--write-sub",
            "--write-auto-sub",
            "--sub-langs",
            lang_arg,
            "--sub-format",
            "vtt",
            "--no-warnings",
            "-o",
            out_tpl,
            url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        vtt_files = sorted(glob.glob(os.path.join(tmpdir, f"{slug}.*.vtt")))
        if not vtt_files:
            raise RuntimeError(
                f"No VTT captions downloaded for {slug} ({url}). stderr: {res.stderr.strip()}"
            )

        # Pick best language match according to config priority
        chosen = vtt_files[0]
        chosen_lang = "unknown"
        for pref in langs:
            for vf in vtt_files:
                base = os.path.basename(vf)
                if f".{pref}." in base:
                    chosen = vf
                    chosen_lang = pref
                    break
            if chosen_lang != "unknown":
                break
        if chosen_lang == "unknown":
            m = re.search(r"\.([^.]+)\.vtt$", os.path.basename(chosen))
            chosen_lang = m.group(1) if m else "unknown"

        with open(chosen, "r", encoding="utf-8") as f:
            cleaned = clean_vtt(f.read())

        header = f"# source: youtube:{yt_id} (lang={chosen_lang})\n\n"
        full_text = header + cleaned + "\n"
        with open(cache_path, "w", encoding="utf-8") as f:
            f.write(full_text)
        return cache_path, full_text, False


def ensure_whisper_model(config: dict) -> str:
    model_rel = config["transcript"].get(
        "whisper_model_path", "_scripts/summaries/cache/models/ggml-large-v3-turbo-q5_0.bin"
    )
    model_path = os.path.join(REPO_ROOT, model_rel)
    if os.path.exists(model_path) and os.path.getsize(model_path) > 10_000_000:
        return model_path
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    url = config["transcript"]["whisper_model_url"]
    print(f"Downloading Whisper model to {model_rel} ...", file=sys.stderr, flush=True)
    tmp_path = model_path + ".part"
    res = subprocess.run([
        "curl", "-fL", "-C", "-", "--http1.1", "--retry", "5", "--retry-delay", "3",
        "-sS", "-o", tmp_path, url,
    ])
    if res.returncode != 0:
        raise RuntimeError(f"Failed to download Whisper model from {url}")
    os.replace(tmp_path, model_path)
    return model_path


def transcribe_mp3_whisper(slug: str, filepath: str, title: str, config: dict, cache_dir: str, force: bool = False):
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{slug}.txt")
    if os.path.exists(cache_path) and not force:
        with open(cache_path, "r", encoding="utf-8") as f:
            return cache_path, f.read(), True

    whisper_cli = shutil.which("whisper-cli") or "/opt/homebrew/bin/whisper-cli"
    if not whisper_cli or not os.path.exists(whisper_cli):
        raise RuntimeError("whisper-cli not found. Install via `brew install whisper-cpp`.")

    model_path = ensure_whisper_model(config)
    base_url = config["transcript"].get("audio_base_url", "https://jeromecyang.github.io/").rstrip("/")
    mp3_url = f"{base_url}/{filepath.lstrip('/')}"
    prompt = f"以下是繁體中文Podcast節目《旅行熱炒店》的逐字稿。本集主題：{title}"

    with tempfile.TemporaryDirectory() as tmpdir:
        mp3_path = os.path.join(tmpdir, f"{slug}.mp3")
        print(f"[{slug}] Downloading audio {mp3_url} ...", file=sys.stderr, flush=True)
        dl = subprocess.run(["curl", "-fsSL", "--http1.1", "--retry", "3", "-o", mp3_path, mp3_url], capture_output=True, text=True)
        if dl.returncode != 0:
            raise RuntimeError(f"Failed to download MP3 {mp3_url}: {dl.stderr.strip()}")

        out_base = os.path.join(tmpdir, slug)
        print(f"[{slug}] Transcribing with whisper-cli ...", file=sys.stderr, flush=True)
        cmd = [
            whisper_cli,
            "-m",
            model_path,
            "-l",
            "zh",
            "--prompt",
            prompt,
            "--carry-initial-prompt",
            "-mc",
            "0",
            "-sns",
            "-nt",
            "-otxt",
            "-of",
            out_base,
            mp3_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        txt_path = out_base + ".txt"
        if res.returncode != 0 or not os.path.exists(txt_path):
            raise RuntimeError(f"whisper-cli failed for {slug}: {res.stderr.strip()}")

        with open(txt_path, "r", encoding="utf-8") as f:
            raw_lines = [ln.strip() for ln in f.read().splitlines() if ln.strip()]

        # Group into readable paragraphs (~8 segments each)
        paragraphs = []
        for i in range(0, len(raw_lines), 8):
            paragraphs.append("".join(raw_lines[i : i + 8]))

        header = f"# source: whisper:{filepath}\n\n"
        full_text = header + "\n\n".join(paragraphs) + "\n"
        with open(cache_path, "w", encoding="utf-8") as f:
            f.write(full_text)
        return cache_path, full_text, False


def pick_length_rule(minutes: float, length_rules: list):
    for rule in length_rules:
        if minutes <= float(rule.get("max_minutes", 999)):
            return rule
    return length_rules[-1]


def build_bundle(slug: str, config: dict, hints: dict, loc_map: dict, fetch: bool, force: bool, cli_preset=None, cli_hint=None, cli_source=None):
    post_path, fm, intro = parse_post(slug)
    cache_dir = os.path.join(REPO_ROOT, config["transcript"]["cache_dir"])
    os.makedirs(cache_dir, exist_ok=True)

    yt_id = ((fm.get("player") or {}).get("youtube") or "").strip()
    filepath = (fm.get("filepath") or "").strip()
    source_mode = cli_source or config["transcript"].get("source", "whisper")
    transcript_text = ""
    transcript_status = "missing"
    from_cache = False

    cache_path = os.path.join(cache_dir, f"{slug}.txt")
    if os.path.exists(cache_path) and not force:
        with open(cache_path, "r", encoding="utf-8") as f:
            transcript_text = f.read()
        transcript_status = "cached"
        from_cache = True
    elif fetch:
        if source_mode == "youtube":
            if yt_id:
                _, transcript_text, from_cache = fetch_youtube_transcript(
                    slug, yt_id, config["transcript"]["youtube_langs"], cache_dir, force=force
                )
                transcript_status = "fetched-youtube"
            else:
                transcript_status = "no-youtube-id"
        elif source_mode == "auto":
            yt_ok = False
            if yt_id:
                try:
                    _, transcript_text, from_cache = fetch_youtube_transcript(
                        slug, yt_id, config["transcript"]["youtube_langs"], cache_dir, force=force
                    )
                    transcript_status = "fetched-youtube"
                    yt_ok = True
                except Exception:
                    yt_ok = False
            if not yt_ok and filepath:
                _, transcript_text, from_cache = transcribe_mp3_whisper(
                    slug, filepath, fm.get("title", ""), config, cache_dir, force=force
                )
                transcript_status = "fetched-whisper"
        else:  # whisper
            if filepath:
                _, transcript_text, from_cache = transcribe_mp3_whisper(
                    slug, filepath, fm.get("title", ""), config, cache_dir, force=force
                )
                transcript_status = "fetched-whisper"
            else:
                transcript_status = "no-filepath"

    clean_transcript_body = re.sub(r"^# source:.*\n+", "", transcript_text).strip()
    t_chars = len(re.sub(r"\s+", "", clean_transcript_body))
    min_thresh = int(config["transcript"].get("min_chars_threshold", 500))
    if t_chars < min_thresh:
        transcript_status += f" (WARNING: only {t_chars} chars < {min_thresh})"

    minutes = parse_duration_minutes(fm.get("duration"))
    length_rule = pick_length_rule(minutes, config["length_rules"])
    ep_hints = hints.get(slug) or {}

    # Preset selection: CLI > hints.yml > auto (guest if guests present else explainer)
    has_guests = bool(fm.get("guests"))
    preset_name = cli_preset or ep_hints.get("preset") or ("guest" if has_guests else "explainer")
    preset = config["presets"][preset_name]

    target_chars = ep_hints.get("target_chars") or length_rule["target_chars"]
    sections = ep_hints.get("sections") or length_rule["sections"]
    tone = ep_hints.get("tone") or preset["tone"]
    extra_parts = [p for p in [ep_hints.get("extra"), cli_hint] if p]
    extra = "\n".join(extra_parts)

    guest_bios = load_guest_bios(fm.get("guests"))
    loc_lines = []
    for lid in fm.get("locations") or []:
        info = loc_map.get(lid)
        if info:
            loc_lines.append(f"- {info['zh-tw']} ({info['en']}) [{lid}]")
        else:
            loc_lines.append(f"- {lid}")

    timeline_lines = []
    for item in fm.get("timeline") or []:
        timeline_lines.append(f"- ({item.get('time', '')}) {item.get('text', '')}")

    bundle = [
        f"# Episode Summary Context Bundle: {slug}",
        "",
        "## Generation Parameters",
        f"- **Slug**: `{slug}`",
        f"- **Post**: `{os.path.relpath(post_path, REPO_ROOT)}`",
        f"- **Duration**: `{fm.get('duration', '?')}` ({minutes:.1f} min -> {length_rule['label']})",
        f"- **Target Length**: {target_chars}",
        f"- **Target Structure**: {sections}",
        f"- **Preset**: `{preset_name}` ({preset['description']})",
        f"- **POV**: {preset['pov']}",
        f"- **Tone**: {tone}",
        f"- **Exemplar**: `{preset.get('exemplar') or 'None'}`",
        f"- **Transcript Status**: {transcript_status} ({t_chars} chars)",
    ]
    if extra:
        bundle.extend(["- **Per-Episode Extra Hints**:", f"  {extra}"])

    bundle.extend(
        [
            "",
            "## Episode Metadata (Authoritative Grounding)",
            f"- **Title**: {fm.get('title', '')}",
            f"- **Excerpt**: {fm.get('excerpt', '')}",
            f"- **Tags**: {', '.join(fm.get('tags') or [])}",
        ]
    )
    if loc_lines:
        bundle.extend(["", "### Locations", *loc_lines])
    if guest_bios:
        bundle.extend(["", "### Guests"])
        for g in guest_bios:
            sub = f"（{g['subtitle']}）" if g["subtitle"] else ""
            bundle.append(f"- **{g['title']}**{sub}: {g['bio']}")
    if intro:
        bundle.extend(["", "### Episode Intro", intro])
    if timeline_lines:
        bundle.extend(["", "### Timeline Chapters", *timeline_lines])

    bundle.extend(["", "## Cleaned Transcript", clean_transcript_body or "(NO TRANSCRIPT AVAILABLE)"])

    bundle_path = os.path.join(cache_dir, f"{slug}.bundle.md")
    with open(bundle_path, "w", encoding="utf-8") as f:
        f.write("\n".join(bundle) + "\n")

    return {
        "slug": slug,
        "duration": fm.get("duration", "?"),
        "preset": preset_name,
        "target_chars": target_chars,
        "transcript_chars": t_chars,
        "transcript_status": transcript_status,
        "from_cache": from_cache,
        "bundle_path": bundle_path,
    }


def validate_summary(slug: str, config: dict, hints: dict):
    spath = os.path.join(REPO_ROOT, "_summaries", f"{slug}.md")
    if not os.path.exists(spath):
        return False, [f"{slug}: missing _summaries/{slug}.md"]
    with open(spath, "r", encoding="utf-8") as f:
        raw = f.read()

    issues = []
    warnings = []

    m = re.match(r"^---\n(?:(.*?)\n)?---\n(.*)$", raw, re.S)
    if not m:
        issues.append("missing YAML front matter (---)")
        body = raw
    else:
        body = m.group(2).strip()

    if "# 內容摘要" in body:
        issues.append("contains duplicate `# 內容摘要` heading")
    if "以下節目內容摘要" in body:
        issues.append("contains duplicate disclaimer text")
    if not re.search(r"^### ", body, re.M):
        issues.append("no `### ` section headings found")
    if re.search(r"^# ", body, re.M):
        issues.append("contains `# ` H1 heading")
    if re.search(r"^## ", body, re.M):
        warnings.append("contains `## ` H2 heading (style.md prefers `### `)")

    chars = len(re.sub(r"\s+", "", body))
    h3_count = len(re.findall(r"^### ", body, re.M))

    # Check against duration length rule
    try:
        _, fm, _ = parse_post(slug)
        minutes = parse_duration_minutes(fm.get("duration"))
        rule = pick_length_rule(minutes, config["length_rules"])
        ep_hints = hints.get(slug) or {}
        target_str = ep_hints.get("target_chars") or rule["target_chars"]
    except Exception:
        target_str = "?"

    # Check for unambiguous Simplified Chinese characters
    found_sc = sorted(set(body) & SC_CHECK_CHARS)
    if found_sc:
        issues.append(f"Simplified Chinese chars detected: {''.join(found_sc)}")

    found_cn_terms = [t for t in CN_TERMS if t in body]
    if found_cn_terms:
        warnings.append(f"possible Mainland terms: {', '.join(found_cn_terms)}")

    status = "OK" if not issues else "FAIL"
    summary_line = f"{slug:6s} [{status}] chars={chars:4d} (target: {target_str})  ###={h3_count}"
    details = [f"  ERROR: {i}" for i in issues] + [f"  WARN:  {w}" for w in warnings]
    return (not issues), [summary_line] + details


def main():
    parser = argparse.ArgumentParser(description="Prepare transcripts/bundles or validate summaries.")
    parser.add_argument("slugs", nargs="+", help="Episode slugs (e.g. ep190 ep266)")
    parser.add_argument("--no-fetch", action="store_true", help="Do not call yt-dlp; use cached transcripts only")
    parser.add_argument("--force", action="store_true", help="Re-fetch transcripts even if cached")
    parser.add_argument("--preset", choices=["explainer", "travelogue", "guest"], help="Override preset")
    parser.add_argument("--source", choices=["whisper", "auto", "youtube"], help="Override transcript source")
    parser.add_argument("--hint", help="Extra one-off hint for all specified slugs")
    parser.add_argument("--validate", action="store_true", help="Validate existing _summaries/<slug>.md files")
    args = parser.parse_args()

    config = load_yaml_file(CONFIG_PATH)
    hints = load_yaml_file(HINTS_PATH)

    if args.validate:
        all_ok = True
        for slug in args.slugs:
            ok, lines = validate_summary(slug, config, hints)
            all_ok = all_ok and ok
            print("\n".join(lines))
        sys.exit(0 if all_ok else 1)

    loc_map = load_locations_map()
    fetched_count = 0
    for idx, slug in enumerate(args.slugs):
        if fetched_count > 0 and not args.no_fetch and (args.source or config["transcript"].get("source")) != "whisper":
            time.sleep(random.uniform(2.0, 4.0))
        info = build_bundle(
            slug,
            config,
            hints,
            loc_map,
            fetch=not args.no_fetch,
            force=args.force,
            cli_preset=args.preset,
            cli_hint=args.hint,
            cli_source=args.source,
        )
        if not info["from_cache"] and not args.no_fetch:
            fetched_count += 1
        print(
            f"{info['slug']:6s} dur={info['duration']:7s} preset={info['preset']:10s} "
            f"target={info['target_chars']:14s} transcript={info['transcript_chars']:5d} chars "
            f"[{info['transcript_status']}] -> {os.path.relpath(info['bundle_path'], REPO_ROOT)}"
        )


if __name__ == "__main__":
    main()
