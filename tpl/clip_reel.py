"""'최고의 순간' 클립 릴스(2026-12-13 대표님 "난 그냥 영상만 보낼게").

대표님이 개인 봇(@a0102_reels_bot)에 녹화한 축구 장면 영상만 보내면 → 5분 확인 때 받아서
세로 릴스(1080x1920)로 편집해 같은 방으로 돌려보낸다. 글자는 넣지 않아도 된다:
  · 장면 이름·훅·캡션·해시태그는 그날 저녁 알림(★ 오늘 추천)이 tpl-chronicle `today-pick` 가지에 남긴 today_pick.json 을 쓴다.
  · 영상에 글을 같이 적어 보내면(캡션) 그 글이 제목이 된다. 둘 다 없으면 '최고의 순간'.
화면: 위 = 빨간 시리즈 칩 + 큰 제목(노란 강조 단어) · 가운데 = 원본 영상(금색 테두리) · 뒤 = TPL 시그니처 배경 ·
      아래 25% 는 비움(인스타 버튼 자리) · 소리는 원본 그대로. 0원(GitHub 공개 저장소 · ffmpeg).
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets" / "fonts" / "BlackHanSans-Regular.ttf"
W, H, FPS = 1080, 1920, 30
MAX_SEC = 60
MAX_MB = 20                         # 텔레그램 봇이 내려받을 수 있는 한도
RED, GOLD, WHITE = (226, 35, 26), (232, 190, 92), (255, 255, 255)
TAGS = ["#해외축구", "#축구", "#최고의순간", "#명장면", "#TPL"]
PICK_URL = "https://raw.githubusercontent.com/tpl-studio/tpl-chronicle/today-pick/today_pick.json"


def is_clip(msg: dict) -> str:
    """영상 메시지면 file_id, 아니면 ''(영상 파일로 보낸 것도 받음)."""
    v = msg.get("video") or msg.get("animation") or {}
    if v.get("file_id"):
        return v["file_id"]
    doc = msg.get("document") or {}
    if str(doc.get("mime_type", "")).startswith("video/"):
        return doc.get("file_id", "")
    return ""


def clip_size_mb(msg: dict) -> float:
    v = msg.get("video") or msg.get("animation") or msg.get("document") or {}
    return float(v.get("file_size") or 0) / 1e6


def today_pick(day: str, fetch=None) -> dict:
    """그날 저녁 알림이 남긴 추천 장면(없거나 날짜가 다르면 {})."""
    try:
        raw = fetch() if fetch else urllib.request.urlopen(PICK_URL, timeout=20).read().decode("utf-8")
        p = json.loads(raw)
    except Exception:  # noqa: BLE001
        return {}
    return p if str(p.get("date", "")) == day else {}


def five_tags(tags) -> list[str]:
    """해시태그 정확히 5개(공통 규칙): 받은 것 먼저, 모자라면 기본으로 채움."""
    out = []
    for t in list(tags or []) + TAGS:
        t = "#" + re.sub(r"[#\s]", "", str(t))
        if len(t) > 1 and t not in out:
            out.append(t)
        if len(out) == 5:
            break
    return out


def _clean(t: str) -> str:
    return str(t or "").replace("·", "/").replace("•", "/")


def plan(note: str, pick: dict) -> dict:
    """화면 글·게시글 정하기. note = 대표님이 영상과 같이 보낸 글(없으면 '')."""
    note = re.sub(r"\s+", " ", note or "").strip()
    if note:
        title, series, hook, key = note[:22], "최고의 순간", "", ""
        body, tags = note, five_tags([])
        if pick and pick.get("title") and (pick.get("player", "") and pick["player"] in note):
            body, tags = pick.get("caption") or note, five_tags(pick.get("hashtags"))
    elif pick:
        title, series = pick.get("title") or pick.get("player") or "최고의 순간", pick.get("series") or "최고의 순간"
        hook, key = pick.get("hook") or "", pick.get("key") or ""
        body, tags = pick.get("caption") or title, five_tags(pick.get("hashtags"))
    else:
        title, series, hook, key, body, tags = "최고의 순간", "최고의 순간", "", "", "해외축구 최고의 순간", five_tags([])
    title, series, hook = _clean(title), _clean(series), _clean(hook)
    return {"title": title, "series": series, "hook": hook, "key": key,
            "post": f"{body}\n\n{' '.join(tags)}", "tags": tags}


def _font(px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), px)


def _wrap(d: ImageDraw.ImageDraw, text: str, f, width: int) -> list[str]:
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    out = []
    for ln in lines:                      # 띄어쓰기 없는 긴 줄은 글자 단위로
        while d.textlength(ln, font=f) > width and len(ln) > 1:
            k = len(ln)
            while k > 1 and d.textlength(ln[:k], font=f) > width:
                k -= 1
            out.append(ln[:k])
            ln = ln[k:]
        out.append(ln)
    return out[:2]


def overlay(p: dict) -> Image.Image:
    """투명 글자 판(한 번만 그림): 위 칩·제목 · 영상 아래 TPL 표시."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    M = int(W * 0.08)
    y = 300                                            # 위 300px 비움(인스타 상단 UI)
    fc = _font(46)
    chip = (p["series"] + (f" | {p['hook']}" if p.get("hook") else "")).replace("·", "/")   # 블랙한산스에 '·' 글자가 없음
    tw = d.textlength(chip, font=fc)
    d.rectangle([M, y, M + tw + 36, y + 70], fill=RED)
    d.text((M + 18, y + 10), chip, font=fc, fill=WHITE)
    y += 96
    ft = _font(92)
    for ln in _wrap(d, p["title"], ft, W - 2 * M):
        x = M
        key = p.get("key") or ""
        if key and key in ln:
            a, b = ln.split(key, 1)
            for part, fill, box in ((a, WHITE, False), (key, (20, 16, 8), True), (b, WHITE, False)):
                if not part:
                    continue
                w = d.textlength(part, font=ft)
                if box:
                    bb = d.textbbox((x, y), part, font=ft)
                    d.rectangle([x - 10, bb[1] - 12, x + w + 10, bb[3] + 12], fill=GOLD)
                d.text((x, y), part, font=ft, fill=fill, stroke_width=0 if box else 3, stroke_fill=(0, 0, 0))
                x += w
        else:
            d.text((x, y), ln, font=ft, fill=WHITE, stroke_width=3, stroke_fill=(0, 0, 0))
        y += 116
    fs = _font(34)
    lab = "TPL SPORTS | 최고의 순간"
    d.text(((W - d.textlength(lab, font=fs)) / 2, int(H * 0.705)), lab, font=fs, fill=(220, 224, 232))
    return img


def signature_bg() -> Image.Image:
    """TPL SPORTS 시그니처 배경(2026-12-13 대표님 "시그니처 배경이 있어야") — 매번 같은 그림이라 계정 색이 됨.
    밤 경기장 남색 + 위쪽 조명 두 개 + 아래 잔디 원근선 + 큰 TPL 그림자 글자. 사진·로고 없음(직접 그림)."""
    import numpy as np
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top, bot = np.array([16, 24, 52], np.float32), np.array([4, 6, 14], np.float32)
    t = (yy / H)[..., None]
    img = top * (1 - t) + bot * t
    for cx in (W * 0.18, W * 0.82):                    # 조명탑 빛
        r = np.sqrt((xx - cx) ** 2 + ((yy - 120) * 1.4) ** 2)
        img += (np.clip(1 - r / 760, 0, 1) ** 2.2)[..., None] * np.array([120, 140, 190], np.float32)
    g = np.clip((yy - H * 0.74) / (H * 0.26), 0, 1)[..., None]   # 아래 잔디 빛
    img = img * (1 - g * 0.35) + g * 0.35 * np.array([10, 46, 26], np.float32)
    im = Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    vx, vy = W / 2, H * 0.60                           # 잔디 원근선(가운데로 모이는 선)
    for k in range(-6, 7):
        d.line([(vx + k * 40, vy), (W / 2 + k * 260, H)], fill=(255, 255, 255, 14), width=2)
    for y in (H * 0.80, H * 0.88, H * 0.97):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 12), width=2)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))       # 아주 옅은 큰 TPL(글자는 따로 그려 섞어야 옅게 나옴)
    f = _font(420)
    ld = ImageDraw.Draw(lay)
    ld.text(((W - ld.textlength("TPL", font=f)) / 2, H * 0.77), "TPL", font=f, fill=(255, 255, 255, 16))
    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")
    ImageDraw.Draw(im).rectangle([0, 0, W, 10], fill=RED)   # 위 빨간 띠
    return im


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def render(src: Path, p: dict, out: Path) -> None:
    """원본 → 세로 릴스. 뒤 = TPL 시그니처 배경, 가운데 = 원본(금색 테두리 · 위 제목 아래 · 아래 25% 피함), 위에 글자 판. 소리 유지."""
    ov = out.with_name(out.stem + "_ov.png")
    bgp = out.with_name(out.stem + "_bg.png")
    overlay(p).save(ov)
    signature_bg().save(bgp)
    tmp = out.with_name(out.stem + ".tmp.mp4")
    fg_y = int(H * 0.50)
    fw = W - 2 * 40
    fc = (f"[0:v]scale={fw}:-2,setsar=1,pad=iw+8:ih+8:4:4:color=0xE8BE5C[fg];"
          f"[1:v][fg]overlay=(W-w)/2:{fg_y}-h/2:shortest=1[v1];"
          f"[v1][2:v]overlay=0:0,fps={FPS},format=yuv420p[v]")
    cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-t", str(MAX_SEC), "-i", str(src), "-loop", "1", "-i", str(bgp), "-i", str(ov),
           "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(tmp)]
    if subprocess.run(cmd).returncode != 0 or not tmp.exists():
        raise RuntimeError("영상 편집 실패(ffmpeg)")
    tmp.replace(out)
    ov.unlink(missing_ok=True)
    bgp.unlink(missing_ok=True)


# ── 텔레그램
def download(tok: str, file_id: str, dest: Path, get=None) -> Path:
    import requests
    get = get or requests.get
    info = get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": file_id}, timeout=30).json()
    path = (info.get("result") or {}).get("file_path")
    if not path:
        raise RuntimeError("영상 받기 실패(20MB 넘으면 봇이 못 받아요)")
    r = get(f"https://api.telegram.org/file/bot{tok}/{path}", timeout=120)
    dest.write_bytes(r.content)
    return dest


def send(tok: str, chat: str, video: Path, post: str) -> bool:
    import requests
    with video.open("rb") as f:
        ok = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo",
                           data={"chat_id": chat, "supports_streaming": "true", "caption": "🎬 최고의 순간 릴스 완성"},
                           files={"video": (video.name, f, "video/mp4")}, timeout=300).ok
    if ok:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": "📋 게시글(복사해서 쓰세요)\n\n" + post[:3900]}, timeout=30)
    return ok
