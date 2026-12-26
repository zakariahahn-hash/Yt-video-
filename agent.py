import asyncio
import base64
import html
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import edge_tts
import feedparser
import requests
from google import genai
from playwright.sync_api import sync_playwright

from uploader import upload_to_instagram_reels, upload_to_youtube

OUT_DIR = Path("output")
WORK_DIR = Path("work")
OUT_DIR.mkdir(exist_ok=True)
WORK_DIR.mkdir(exist_ok=True)

USER_AGENT = "FreeAutoDocAgent/1.0 (https://github.com/; educational documentary bot)"
VOICE_NAME = os.getenv("TTS_VOICE", "hi-IN-MadhurNeural")


def fetch_trending_topic() -> str:
    override = os.getenv("TOPIC_OVERRIDE", "").strip()
    if override:
        print(f"[Topic] Using manual override: {override}")
        return override

    # Try Google Trends India RSS (100% Free)
    try:
        feed = feedparser.parse("https://trends.google.com/trending/rss?geo=IN")
        if feed.entries:
            topic = feed.entries[0].title.strip()
            print(f"[Topic] Found Google Trends India topic: {topic}")
            return topic
    except Exception as exc:
        print(f"[Topic] Trends RSS warning: {exc}")

    # Fallback: Wikipedia On-This-Day Featured Events (100% Free)
    today = datetime.utcnow()
    url = f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{today.month:02d}/{today.day:02d}"
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    resp.raise_for_status()
    events = resp.json().get("selected", [])
    if events:
        ev = events[0]
        topic = f"{ev.get('year', '')} - {ev.get('text', 'Historical Mystery')}"
        print(f"[Topic] Using Wikipedia On-This-Day: {topic}")
        return topic

    return "Operation Mincemeat 1943: How a Secret Plan Fooled Hitler"


def generate_beat_plan(topic: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing! Add it to GitHub Repository Secrets.")

    client = genai.Client(api_key=api_key)
    prompt = f"""You are a documentary filmmaker making a gripping Hindi/Hinglish Vox-style explainer video.
Topic: {topic}

Return ONLY valid JSON (no markdown fences) with this exact structure:
{{
  "title": "Catchy Hinglish YouTube Title (max 85 chars)",
  "topic_short": "2-3 word archive label",
  "description": "Engaging 3-sentence Hindi/Hinglish YouTube description",
  "tags": ["history", "facts", "hindi", "documentary", "explained"],
  "beats": [
    {{
      "chapter": "CHAPTER 01",
      "headline": "Short punchy English/Hinglish headline (max 7 words)",
      "big_stat": "Optional big number or year like '1943' or '1,60,000' or ''",
      "stamp": "Optional 1-2 word stamp like 'TOP SECRET' or 'VERIFIED' or ''",
      "image_query": "2-4 English keywords to search Wikimedia Commons photo/map",
      "narration": "2 natural spoken Hindi sentences in Devanagari script (15-22 words) for TTS voiceover."
    }}
  ]
}}

Create exactly 6 beats that tell a complete mini-story (Hook -> Problem -> Twist -> Proof -> Impact -> Ending).
"""
    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    plan = json.loads(resp.text)
    (OUT_DIR / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    return plan


def fetch_wikimedia_image(query: str, out_path: Path) -> tuple[Path | None, str]:
    try:
        params = {
            "action": "query",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrlimit": 5,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1280,
            "format": "json",
        }
        r = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=20,
        )
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            img_url = info.get("thumburl") or info.get("url")
            if not img_url or not any(ext in img_url.lower() for ext in (".jpg", ".jpeg", ".png")):
                continue
            img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=25)
            if img_resp.status_code == 200 and len(img_resp.content) > 5000:
                out_path.write_bytes(img_resp.content)
                title = page.get("title", "Wikimedia Commons")
                credit = f"{title} via Wikimedia Commons ({img_url})"
                return out_path, credit
    except Exception as exc:
        print(f"[Wikimedia] Image lookup warning for '{query}': {exc}")
    return None, ""


async def synth_voice(text: str, mp3_path: Path):
    communicate = edge_tts.Communicate(text, VOICE_NAME, rate="+4%")
    await communicate.save(str(mp3_path))


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
    ]
    out = subprocess.check_output(cmd).decode().strip()
    return max(2.5, float(out))


def render_beat_card(page, template_html: str, beat: dict, idx: int, topic_short: str, img_path: Path | None, width: int, height: int, out_png: Path):
    is_portrait = height > width
    img_html = '<div class="photo-fallback">ARCHIVAL RECORD</div>'
    if img_path and img_path.exists():
        b64 = base64.b64encode(img_path.read_bytes()).decode()
        mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        img_html = f'<img src="data:{mime};base64,{b64}" alt="archive">'

    stamp = (beat.get("stamp") or "").strip()
    stamp_html = f'<div class="stamp">{html.escape(stamp)}</div>' if stamp else ""
    stat = (beat.get("big_stat") or "").strip()
    stat_html = f'<div class="big-stat-box"><div class="big-stat">{html.escape(stat)}</div></div>' if stat else ""

    rendered = (
        template_html
        .replace("{{WIDTH}}", str(width))
        .replace("{{HEIGHT}}", str(height))
        .replace("{{LAYOUT_CLASS}}", "layout-portrait" if is_portrait else "layout-landscape")
        .replace("{{PHOTO_HEIGHT}}", "620" if is_portrait else "520")
        .replace("{{HEADLINE_SIZE}}", "56" if is_portrait else "62")
        .replace("{{STAT_SIZE}}", "76" if is_portrait else "86")
        .replace("{{CAPTION_SIZE}}", "38" if is_portrait else "34")
        .replace("{{STAMP_HTML}}", stamp_html)
        .replace("{{IMG_HTML}}", img_html)
        .replace("{{BEAT_NUM}}", f"{idx + 1:02d}")
        .replace("{{TOPIC_SHORT}}", html.escape(topic_short))
        .replace("{{CHAPTER_LABEL}}", html.escape(beat.get("chapter", f"PART {idx + 1}")))
        .replace("{{HEADLINE}}", html.escape(beat.get("headline", "")))
        .replace("{{STAT_HTML}}", stat_html)
        .replace("{{CAPTION}}", html.escape(beat.get("narration", "")))
    )
    page.set_viewport_size({"width": width, "height": height})
    page.set_content(rendered, wait_until="load")
    page.screenshot(path=str(out_png), type="png")


def build_video(beats: list[dict], beat_assets: list[dict], width: int, height: int, out_mp4: Path):
    clip_paths = []
    for i, asset in enumerate(beat_assets):
        clip_mp4 = WORK_DIR / f"clip_{width}x{height}_{i:02d}.mp4"
        dur = asset["duration"] + 0.35
        frames = int(dur * 30)
        png_path = asset[f"png_{width}x{height}"]
        # Smooth Ken Burns subtle zoom-in + synced beat audio
        vf = (
            f"scale={width}:{height},zoompan=z='min(zoom+0.0005,1.08)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30,"
            f"format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(png_path),
            "-i", str(asset["mp3"]),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "160k",
            "-t", f"{dur:.2f}",
            "-shortest",
            str(clip_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_paths.append(clip_mp4)

    concat_txt = WORK_DIR / f"concat_{width}x{height}.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in clip_paths), encoding="utf-8")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy", str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"[Render] Saved {out_mp4} ({width}x{height})")


def main():
    topic = fetch_trending_topic()
    plan = generate_beat_plan(topic)
    beats = plan.get("beats", [])
    topic_short = plan.get("topic_short", "ARCHIVE")
    template_html = Path("scene_template.html").read_text(encoding="utf-8")
    format_mode = os.getenv("FORMAT_MODE", "both").lower()

    credits = []
    beat_assets = []

    for i, beat in enumerate(beats):
        img_path, credit = fetch_wikimedia_image(beat.get("image_query", topic), WORK_DIR / f"img_{i:02d}.jpg")
        if credit:
            credits.append(credit)
        mp3_path = WORK_DIR / f"voice_{i:02d}.mp3"
        asyncio.run(synth_voice(beat["narration"], mp3_path))
        dur = get_audio_duration(mp3_path)
        beat_assets.append({"img": img_path, "mp3": mp3_path, "duration": dur})

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for i, beat in enumerate(beats):
            if format_mode in ("youtube", "both"):
                p16 = WORK_DIR / f"card_1920x1080_{i:02d}.png"
                render_beat_card(page, template_html, beat, i, topic_short, beat_assets[i]["img"], 1920, 1080, p16)
                beat_assets[i]["png_1920x1080"] = p16
            if format_mode in ("shorts", "both"):
                p9 = WORK_DIR / f"card_1080x1920_{i:02d}.png"
                render_beat_card(page, template_html, beat, i, topic_short, beat_assets[i]["img"], 1080, 1920, p9)
                beat_assets[i]["png_1080x1920"] = p9
        browser.close()

    yt_video = OUT_DIR / "youtube_16x9.mp4"
    ig_video = OUT_DIR / "reels_shorts_9x16.mp4"

    if format_mode in ("youtube", "both"):
        build_video(beats, beat_assets, 1920, 1080, yt_video)
    if format_mode in ("shorts", "both"):
        build_video(beats, beat_assets, 1080, 1920, ig_video)

    full_desc = plan.get("description", "")
    if credits:
        full_desc += "\n\nArchival Media Credits (Wikimedia Commons):\n" + "\n".join(f"- {c}" for c in credits)
    (OUT_DIR / "metadata.txt").write_text(
        f"TITLE: {plan.get('title', topic)}\n\nDESCRIPTION:\n{full_desc}\n\nTAGS: {', '.join(plan.get('tags', []))}\n",
        encoding="utf-8",
    )

    if os.getenv("AUTO_UPLOAD", "false").lower() == "true":
        if yt_video.exists():
            upload_to_youtube(str(yt_video), plan.get("title", topic), full_desc, plan.get("tags", []))
        base_url = os.getenv("PUBLIC_VIDEO_BASE_URL", "").strip()
        if ig_video.exists() and base_url:
            upload_to_instagram_reels(base_url, f"{plan.get('title', topic)}\n\n{plan.get('description', '')}")


if __name__ == "__main__":
    main()
