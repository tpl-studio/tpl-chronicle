"""'최고의 순간' 클립 릴스(2026-12-13 대표님 "난 그냥 영상만 보낼게" · "저렇게 하이라이트 작업해 주는 거야").

대표님이 개인 봇(@a0102_reels_bot)에 녹화한 축구 장면 영상만 보내면 → 5분 확인 때 받아서
'최고의 순간' 릴스(1080x1920 · 번호 없음 — 2026-12-14)로 편집해 같은 방으로 돌려보낸다. 예전 호날두 #1 릴스와 같은 틀:
  · 위: 라임색 'TPL SPORTS' 알약 → 회색 대진(유벤투스 vs 레알 마드리드) → 흰 큰 이름 → 라임 '최고의 순간 #N'
  · 가운데: 원본 영상(가로 꽉 · 위아래 라임 줄) + 왼쪽 위 라임 칩(챔스 8강 바이시클킥) + 오른쪽 위 옅은 @tpl_sports_news
  · 아래: 날짜(2018.04.03) → '매일 새로운 축구 소식은? @tpl_sports_news' → '간지는 [TPL]에서'
  · 배경: 밤 축구장(대표님 "축구장 느낌") — 검정에 가까운 남색 + 위 조명 + 아래 잔디 줄무늬(직접 그림 · 사진 없음)
  · 하이라이트: 원본 한 번 → 마지막 장면을 느리게 다시(0.5배)로 한 번 더. 소리는 원본(다시 보기 구간은 조용히).
글(대진·이름·칩·날짜·게시글·해시태그 5개)은 그날 저녁 알림(★ 오늘 추천)이 tpl-chronicle `today-pick` 가지에 남긴
today_pick.json 을 쓴다. 영상에 글을 같이 적어 보내면 그 글이 이름 줄이 된다. 번호(#N)는 상태에 저장해 1씩 늘림.
0원(GitHub 공개 저장소 · ffmpeg).
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets" / "fonts" / "NotoSansCJKkr-Black.otf"
W, H, FPS = 1080, 1920, 30
MAX_SEC = 45
MAX_MB = 20                         # 텔레그램 봇이 내려받을 수 있는 한도
REPLAY_SEC = 3.0                    # 마지막 몇 초(골 장면)를 느리게 다시 볼지
TARGET_SEC = 15.0                   # 2026-12-13 대표님 "너무 짧다 15초 기준" — 짧은 녹화도 다시 보기로 15초를 채움
LIME, WHITE, GREY, BLACK = (195, 230, 40), (255, 255, 255), (120, 120, 120), (0, 0, 0)
BAND_TOP, BAND_MAXH = 545, 560      # 영상 띠(예전 릴스 위치 · 아래 25% 위)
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


def plan(note: str, pick: dict, no: int) -> dict:
    """화면 글·게시글 정하기. note = 대표님이 영상과 같이 보낸 글(없으면 ''), no = 최고의 순간 번호."""
    note = re.sub(r"\s+", " ", note or "").strip()
    use_pick = bool(pick) and (not note or bool(pick.get("player") and pick["player"] in note))
    pk = pick if use_pick else {}
    name = note[:16] if note else (pk.get("name") or pk.get("player") or "해외축구")
    body = pk.get("caption") or f"{name} — 최고의 순간"
    tags = five_tags(pk.get("hashtags"))
    return {"no": no, "name": name, "match": pk.get("match", ""), "chip": pk.get("chip", ""),
            "date": pk.get("date_text", ""), "post": f"최고의 순간 · {name}\n{body}\n\n{' '.join(tags)}", "tags": tags}


def _font(px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), px)


def _fit(d: ImageDraw.ImageDraw, text: str, px: int, width: int) -> ImageFont.FreeTypeFont:
    f = _font(px)
    while d.textlength(text, font=f) > width and px > 40:
        px -= 4
        f = _font(px)
    return f


def _center(d, y, text, f, fill):
    d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


def stadium_bg(seed: int = 7) -> Image.Image:
    """관중석에서 내려다보는 밤 축구장(대표님 "실제 관중석에서 보는 듯한 입체감") — 매번 같은 그림이라 계정 얼굴이 됨.
    위: 둥글게 휘어 멀어지는 관중석 층(관중 점·층 사이 난간) + 조명탑 빛 · 아래: 소실점으로 모이는 잔디 줄무늬·라인.
    글자가 잘 읽히게 전체를 어둡게. 사진·로고 없음(직접 그림)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32) + np.array([5, 6, 12], np.float32)
    # ① 관중석: 화면 가운데가 낮게 휜 층(원근) — 멀수록(위) 촘촘·작게
    top_end = BAND_TOP - 10
    curve = 70 * ((xx - W / 2) / (W / 2)) ** 2        # 가장자리가 위로 휨
    u = np.clip((yy + curve) / top_end, 0, 1)          # 0=맨 위(먼 곳) 1=영상 바로 위(가까운 곳)
    depth = u ** 1.6
    row = (depth * 34).astype(np.int32)                # 층 번호
    frac = depth * 34 - row
    seat_w = 6 + 18 * depth                            # 가까울수록 관중이 큼
    col = ((xx + row * 7) / seat_w).astype(np.int32)
    palette = np.array([[180, 40, 40], [230, 230, 235], [40, 70, 170], [200, 190, 60], [60, 60, 70], [150, 150, 160]], np.float32)
    key = (row * 7919 + col * 104729) % 997
    pick = palette[key % len(palette)]
    jitter = (rng.random((H, W)) * 0.5 + 0.5).astype(np.float32)[..., None]
    head = ((frac > 0.18) & (frac < 0.78)).astype(np.float32)[..., None]
    crowd = pick * jitter * head * (0.10 + 0.22 * depth[..., None])
    rail = ((frac > 0.9) | (frac < 0.06)).astype(np.float32)[..., None] * np.array([18, 20, 28], np.float32)
    stand = (yy + curve < top_end)[..., None].astype(np.float32)
    img = img * (1 - stand) + (np.array([10, 11, 18], np.float32) + crowd + rail) * stand
    # ② 조명탑 빛(양쪽 위)
    for cx in (W * 0.08, W * 0.92):
        r = np.sqrt((xx - cx) ** 2 + ((yy + 60) * 1.25) ** 2)
        img += (np.clip(1 - r / 820, 0, 1) ** 2.6)[..., None] * np.array([90, 105, 130], np.float32)
    # ③ 잔디: 영상 아래부터 — 소실점(영상 띠 쪽)으로 모이는 줄무늬
    g0 = BAND_TOP + BAND_MAXH + 24
    vx, vy = W / 2, g0 - 900                           # 소실점(화면 위 밖)
    ang = np.arctan2(xx - vx, yy - vy)
    stripe = ((np.floor(ang / 0.055) % 2) == 0).astype(np.float32)
    t = np.clip((yy - g0) / (H - g0), 0, 1)
    grass = (np.array([14, 52, 26], np.float32) + stripe[..., None] * np.array([5, 16, 8], np.float32)) * (0.55 + 0.45 * t[..., None])
    pitch = (yy >= g0)[..., None].astype(np.float32)
    img = img * (1 - pitch) + grass * pitch
    img *= (0.80 + 0.20 * (1 - np.abs(xx - W / 2) / (W / 2)))[..., None]   # 가장자리 어둡게(비네트)
    im = Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB")
    d = ImageDraw.Draw(im)
    d.line([(0, g0 + 30), (W, g0 + 30)], fill=(70, 110, 80), width=3)     # 터치라인
    for k in (-1, 1):                                                       # 페널티 박스 옆선(원근)
        x1 = vx + k * 420
        d.line([(vx + k * 160, g0 + 30), (x1, H)], fill=(55, 95, 65), width=3)
    d.arc([W / 2 - 260, H - 150, W / 2 + 260, H + 150], 180, 360, fill=(55, 95, 65), width=3)
    return im


def seats_fg(band_bottom: int) -> Image.Image:
    """앞줄 관중석 의자(대표님 "관중석 의자에서 경기 보는 듯하게") — 화면 아래에서 영상 쪽으로 작아지는 의자 등받이 줄 +
    양옆 관중 뒷모습 몇. 영상 아랫부분을 살짝 가려서 '내 자리에서 앞을 보는' 깊이가 생김. 투명 판."""
    from PIL import ImageFilter
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rows, y, h = [], H + 40, 300.0                     # 가까운 줄부터(아래) 위로
    while y - h > band_bottom - 70 and len(rows) < 8:
        rows.append((y - h, h))
        y -= h * 0.80
        h *= 0.68
    for i, (top, h) in reversed(list(enumerate(rows))):   # 먼 줄부터 그려서 가까운 줄이 덮게
        sw = h * 0.95
        gap = h * 0.16
        shade = 0.45 + 0.55 * (1 - i / max(1, len(rows) - 1))          # 가까울수록 밝게
        base = tuple(int(c * shade) for c in (150, 24, 30))             # 빨간 플라스틱 의자
        hi = tuple(int(c * shade) for c in (205, 60, 62))
        off = (i % 2) * (sw + gap) / 2
        d.rectangle([0, top + h * 0.78, W, top + h + 8], fill=(4, 5, 9, 255))      # 줄 사이 그림자(통로)
        x = -off
        while x < W:
            d.rounded_rectangle([x, top, x + sw, top + h * 0.86], radius=h * 0.22, fill=base + (255,))
            d.rounded_rectangle([x + sw * 0.12, top + h * 0.08, x + sw * 0.88, top + h * 0.20], radius=h * 0.06, fill=hi + (255,))
            x += sw + gap
    heads = Image.new("RGBA", (W, H), (0, 0, 0, 0))   # 양옆 관중 뒷모습(살짝 흐리게 = 초점 밖)
    dh = ImageDraw.Draw(heads)
    for cx, side in ((W * 0.035, -1), (W * 0.965, 1)):   # 맨 앞줄 양끝 관중(화면 밖으로 반쯤 잘림)
        r = 92
        hy = H - 300
        dh.ellipse([cx - r * 2.4, hy + r * 0.9, cx + r * 2.4, H + 260], fill=(10, 11, 16, 235))         # 어깨
        dh.rounded_rectangle([cx - r * 0.45, hy + r * 0.6, cx + r * 0.45, hy + r * 1.4], radius=20, fill=(12, 13, 18, 235))  # 목
        dh.ellipse([cx - r, hy - r * 1.15, cx + r, hy + r * 0.95], fill=(14, 15, 20, 240))             # 머리
    img = Image.alpha_composite(img, heads.filter(ImageFilter.GaussianBlur(9)))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # 글자 읽히게 아래쪽 살짝 어둡게
    ds = ImageDraw.Draw(sh)
    for k in range(0, 520, 4):
        ds.rectangle([0, band_bottom + 20 + k, W, band_bottom + 24 + k], fill=(0, 0, 0, int(110 * (1 - abs(k - 260) / 260))))
    return Image.alpha_composite(img, sh)


CYAN, VIOLET = (60, 230, 255), (150, 90, 255)


def _glow(layer_fn, blur: int = 14) -> Image.Image:
    """빛나는 선: 굵게 그려 흐리게(빛) + 가늘게 다시(심)."""
    from PIL import ImageFilter
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer_fn(ImageDraw.Draw(g), 3.0)
    core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer_fn(ImageDraw.Draw(core), 1.0)
    return Image.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur)), core)


def future_bg(band_bottom: int) -> Image.Image:
    """미래 경기장(2026-12-13 대표님 "미래세계관") — 홈페이지·점집 홀로그램과 같은 결.
    위: 빛 선으로 된 관중석 층(시안·보라 호) + 떠 있는 조명 링 · 아래: 내 앞의 네온 좌석 줄 + 바닥 격자(원근)
    · 영상 자리 아래로 떨어지는 투사 빛. 깜빡임·줄무늬·번짐 효과 없음(점집 때 눈 아프다고 하심)."""
    import numpy as np
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32) + np.array([4, 6, 16], np.float32)
    r = np.sqrt((xx - W / 2) ** 2 + ((yy - BAND_TOP) * 1.6) ** 2)
    img += (np.clip(1 - r / 1100, 0, 1) ** 2)[..., None] * np.array([10, 30, 60], np.float32)   # 가운데 은은한 빛
    im = Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB").convert("RGBA")

    def stands(d, k):                                   # 위 관중석: 아래로 볼록한 호 여러 겹(멀수록 촘촘)
        for i in range(9):
            t = i / 8
            y = 40 + (BAND_TOP - 120) * (t ** 1.3)
            c = tuple(int(CYAN[j] * (1 - t) + VIOLET[j] * t) for j in range(3))
            a = int(70 + 90 * t)
            d.arc([-260, y - 260 + 30 * t, W + 260, y + 120 + 40 * t], 20, 160, fill=c + (a,), width=max(1, int(2 * k)))
        d.ellipse([W / 2 - 330, 10, W / 2 + 330, 70], outline=CYAN + (150,), width=max(1, int(3 * k)))   # 떠 있는 조명 링

    def floor(d, k):                                    # 아래: 원근 격자 바닥 + 네온 좌석 줄
        vy = band_bottom + 30
        for i in range(-9, 10):
            d.line([(W / 2 + i * 30, vy), (W / 2 + i * 260, H)], fill=CYAN + (55,), width=max(1, int(1.5 * k)))
        y, h = vy, 16.0
        while y < H:
            d.line([(0, y), (W, y)], fill=CYAN + (45,), width=max(1, int(1.5 * k)))
            y += h
            h *= 1.32
        rows, y, h = 0, H - 40, 150.0                   # 네온 좌석 등받이(가까울수록 크게)
        while y > band_bottom + 260 and rows < 4:
            sw, gap = h * 0.9, h * 0.22
            x = -(rows % 2) * (sw + gap) / 2
            col = VIOLET if rows % 2 else CYAN
            while x < W:
                d.rounded_rectangle([x, y - h * 0.8, x + sw, y], radius=h * 0.2, outline=col + (150 - rows * 25,), width=max(1, int(2 * k)))
                x += sw + gap
            y -= h * 0.95
            h *= 0.7
            rows += 1

    im = Image.alpha_composite(im, _glow(stands, 10))
    im = Image.alpha_composite(im, _glow(floor, 8))
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # 전광판 아래 투사 빛(사다리꼴로 퍼지며 옅어짐)
    db = ImageDraw.Draw(beam)
    for k in range(0, 360, 6):
        a = int(60 * (1 - k / 360))
        db.rectangle([140 - k * 0.6, band_bottom + k, W - 140 + k * 0.6, band_bottom + k + 6], fill=(60, 200, 255, a // 3))
    im = Image.alpha_composite(im, beam)
    return im.convert("RGB")


def future_band(p: dict, band_h: int, replay: bool) -> Image.Image:
    """홀로그램 전광판 테두리: 빛나는 시안 테두리 + 라임 모서리 조준 표시 + 칩."""
    from PIL import ImageFilter
    img = Image.new("RGBA", (W, band_h), (0, 0, 0, 0))
    g = Image.new("RGBA", (W, band_h), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g)
    dg.rectangle([2, 2, W - 3, band_h - 3], outline=CYAN + (220,), width=8)
    img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    d.rectangle([1, 1, W - 2, band_h - 2], outline=CYAN + (255,), width=3)
    L = 70
    for (x, y, sx, sy) in ((14, 14, 1, 1), (W - 14, 14, -1, 1), (14, band_h - 14, 1, -1), (W - 14, band_h - 14, -1, -1)):
        d.line([(x, y), (x + sx * L, y)], fill=LIME, width=6)
        d.line([(x, y), (x, y + sy * L)], fill=LIME, width=6)
    fc = _font(38)
    chip = "REPLAY · 0.5x" if replay else p.get("chip", "")
    if chip:
        cw = d.textlength(chip, font=fc)
        d.rectangle([30, 40, 30 + cw + 36, 102], fill=(4, 10, 24, 210), outline=CYAN, width=3)
        d.text((48, 44), chip, font=fc, fill=CYAN if replay else LIME)
    fw = _font(28)
    d.text((W - 40 - d.textlength("@tpl_sports_news", font=fw), 48), "@tpl_sports_news", font=fw, fill=(200, 240, 255, 130))
    return img


def future_overlay(p: dict, band_bottom: int) -> Image.Image:
    """미래판 글자: 같은 틀(TPL SPORTS → 대진 → 이름 → 최고의 순간 #N) + 아래 'ARCHIVE 날짜'. 제목에 시안 빛."""
    from PIL import ImageFilter
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fp = _font(38)
    t = "TPL SPORTS"
    tw = d.textlength(t, font=fp)
    x0, y0 = (W - tw) / 2 - 34, 92
    d.rounded_rectangle([x0, y0, x0 + tw + 68, y0 + 68], radius=34, fill=(4, 10, 24, 200), outline=CYAN, width=3)
    d.text((x0 + 34, y0 + 8), t, font=fp, fill=CYAN)
    if p.get("match"):
        _center(d, 205, p["match"].upper(), _font(36), (150, 190, 220))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow)
    fn = _fit(d, p["name"], 96, W - 120)
    ft = _font(96)
    no = "최고의 순간"                                 # 2026-12-14 대표님 "샵 이거 없애야" — 번호 안 씀
    _center(dg, 255, p["name"], fn, CYAN + (200,))
    _center(dg, 373, no, ft, LIME + (220,))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(img)
    _center(d, 255, p["name"], fn, WHITE)
    _center(d, 373, no, ft, LIME)
    by = band_bottom
    if p.get("date"):
        _center(d, by + 60, "ARCHIVE  " + p["date"], _font(54), (200, 240, 255))
    _center(d, by + 170, "매일 새로운 축구 소식은?", _font(42), WHITE)
    _center(d, by + 228, "@tpl_sports_news", _font(42), CYAN)
    f = _font(64)
    a, b, c = "간지는 ", "TPL", "에서"
    total = d.textlength(a, font=f) + d.textlength(b, font=f) + 24 + d.textlength(c, font=f)
    x, yy = (W - total) / 2, by + 330
    d.text((x, yy), a, font=f, fill=WHITE)
    x += d.textlength(a, font=f)
    bw = d.textlength(b, font=f)
    d.rounded_rectangle([x, yy + 6, x + bw + 24, yy + 86], radius=10, fill=LIME)
    d.text((x + 12, yy), b, font=f, fill=BLACK)
    d.text((x + bw + 24, yy), c, font=f, fill=WHITE)
    return img


def overlay(p: dict) -> Image.Image:
    """투명 글자 판(한 번만 그림) — 예전 '최고의 순간 #1' 틀 그대로."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fp = _font(40)                                   # TPL SPORTS 알약
    t = "TPL SPORTS"
    tw = d.textlength(t, font=fp)
    x0, y0 = (W - tw) / 2 - 34, 70
    d.rounded_rectangle([x0, y0, x0 + tw + 68, y0 + 72], radius=36, outline=LIME, width=4)
    d.text((x0 + 34, y0 + 8), t, font=fp, fill=LIME)
    if p.get("match"):
        _center(d, 200, p["match"], _font(38), GREY)
    _center(d, 255, p["name"], _fit(d, p["name"], 96, W - 120), WHITE)
    _center(d, 373, "최고의 순간", _font(96), LIME)
    by = BAND_TOP + BAND_MAXH                        # 영상 띠 아래
    if p.get("date"):
        _center(d, by + 50, p["date"], _font(62), WHITE)
    _center(d, by + 170, "매일 새로운 축구 소식은?", _font(42), WHITE)
    _center(d, by + 228, "@tpl_sports_news", _font(42), LIME)
    f = _font(64)                                    # 간지는 [TPL]에서
    a, b, c = "간지는 ", "TPL", "에서"
    total = d.textlength(a, font=f) + d.textlength(b, font=f) + 24 + d.textlength(c, font=f)
    x, yy = (W - total) / 2, by + 330
    d.text((x, yy), a, font=f, fill=WHITE)
    x += d.textlength(a, font=f)
    bw = d.textlength(b, font=f)
    d.rounded_rectangle([x, yy + 6, x + bw + 24, yy + 86], radius=10, fill=LIME)
    d.text((x + 12, yy), b, font=f, fill=BLACK)
    d.text((x + bw + 24, yy), c, font=f, fill=WHITE)
    return img


def band_overlay(p: dict, band_h: int, replay: bool) -> Image.Image:
    """영상 띠 위에 얹는 것: 위아래 라임 줄 · 왼쪽 위 칩 · 오른쪽 위 옅은 계정 · (다시 보기 땐 '다시 보기' 칩)."""
    img = Image.new("RGBA", (W, band_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 5], fill=LIME)
    d.rectangle([0, band_h - 6, W, band_h], fill=LIME)
    fc = _font(40)
    chip = "다시 보기 · 0.5배" if replay else p.get("chip", "")
    if chip:
        cw = d.textlength(chip, font=fc)
        d.rectangle([0, 34, cw + 36, 100], fill=LIME)
        d.text((18, 38), chip, font=fc, fill=BLACK)
    fw = _font(30)
    d.text((W - 24 - d.textlength("@tpl_sports_news", font=fw), 30), "@tpl_sports_news", font=fw, fill=(255, 255, 255, 110))
    return img


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def probe(src: Path) -> tuple[int, int, float, bool]:
    """(가로, 세로, 길이초, 소리 있음) — ffmpeg -i 출력에서 읽음(ffprobe 없어도 됨)."""
    err = subprocess.run([_ffmpeg(), "-i", str(src)], capture_output=True, text=True).stderr
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", err)
    dm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)
    rm = re.search(r"rotate\s*:\s*(-?\d+)|displaymatrix: rotation of (-?[\d.]+)", err)
    if rm and abs(int(float(rm.group(1) or rm.group(2)))) in (90, 270):
        w, h = h, w
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3)) if dm else 0.0
    return w, h, dur, "Audio:" in err


def video_box(src: Path, vw: int, vh: int, dur: float) -> tuple[int, int, int, int] | None:
    """화면 녹화에서 '움직이는 영상' 자리만 찾기(2026-12-14 · 유튜브 화면을 통째로 녹화하면 댓글·구독 버튼이 들어가던 문제).
    12장을 작게 뽑아 장면 사이 달라진 곳(움직임)이 모인 가장 큰 가로·세로 띠를 고름. 못 찾으면 None(전체 사용)."""
    import numpy as np
    sw = 160
    sh = max(2, int(round(vh * sw / vw / 2)) * 2)
    n = 12
    fps = max(n / max(dur, 1.0), 0.5)
    r = subprocess.run([_ffmpeg(), "-loglevel", "error", "-i", str(src), "-vf", f"fps={fps:.3f},scale={sw}:{sh},format=gray",
                        "-frames:v", str(n), "-f", "rawvideo", "-"], capture_output=True)
    buf = np.frombuffer(r.stdout, np.uint8)
    k = buf.size // (sw * sh)
    if k < 3:
        return None
    fr = buf[: k * sw * sh].reshape(k, sh, sw).astype(np.float32)
    mot = np.abs(np.diff(fr, axis=0)).mean(axis=0)            # 자리별 평균 변화
    if mot.max() < 4:
        return None

    def span(v, gap):
        v = np.convolve(v, np.ones(5) / 5, mode="same")         # 살짝 부드럽게
        th = max(2.0, v.max() * 0.12)
        idx = np.where(v > th)[0]
        if not len(idx):
            return 0, 0
        segs, s0, prev = [], idx[0], idx[0]
        for i in idx[1:]:
            if i - prev > gap:                                  # 작은 틈(정지된 잔디 등)은 이어 붙임
                segs.append((s0, prev + 1))
                s0 = i
            prev = i
        segs.append((s0, prev + 1))
        return max(segs, key=lambda t: t[1] - t[0])

    y0, y1 = span(mot.mean(axis=1), max(2, int(sh * 0.04)))
    x0, x1 = span(mot[y0:y1].mean(axis=0), max(2, int(sw * 0.06))) if y1 > y0 else (0, sw)
    if (x1 - x0) > sw * 0.75:                                   # 영상은 보통 화면 가로 꽉 — 오른쪽 아이콘 자리 등은 무시
        x0, x1 = 0, sw
    if (y1 - y0) < sh * 0.15 or (x1 - x0) < sw * 0.3:
        return None
    if (y1 - y0) > sh * 0.92 and (x1 - x0) > sw * 0.92:
        return None                                            # 이미 영상만 있는 녹화
    sx, sy = vw / sw, vh / sh
    X, Y = int(x0 * sx), int(y0 * sy)
    Wc, Hc = int((x1 - x0) * sx) // 2 * 2, int((y1 - y0) * sy) // 2 * 2
    return X, Y, max(2, Wc), max(2, Hc)


def segments(dur: float, target: float = TARGET_SEC) -> list[tuple[float, float, float, float, bool]]:
    """15초 구성 → [(시작, 끝, 속도, 확대, 다시보기?)].
    · 녹화가 길면(> 목표-다시보기) 골이 나오는 끝쪽만 남기고 마지막 3초를 0.5배로.
    · 짧으면 원본 + 0.5배 다시 보기, 그래도 모자라면 더 가까이(1.35배 확대)·더 느리게 한 번 더. 합계 = 목표 길이."""
    if dur <= 0.5:
        return [(0.0, dur, 1.0, 1.0, False)]
    r = min(REPLAY_SEC, dur * 0.5)
    slow = 0.5
    main_len = min(dur, target - r / slow)
    segs = [(dur - main_len, dur, 1.0, 1.0, False)]
    left = target - main_len
    if left <= 0.05:
        return segs
    first = min(r / slow, left)                       # 0.5배 다시 보기(필요하면 앞부분만)
    segs.append((dur - first * slow, dur, slow, 1.0, True))
    left -= first
    if left > 0.3:                                    # 아직 모자라면: 확대해서 더 느리게 한 번 더
        sp = max(0.3, min(0.5, r / left))
        seg = min(r, left * sp)
        segs.append((dur - seg, dur, sp, 1.35, True))
        left -= seg / sp
    while left > 0.3 and len(segs) < 8:               # 그래도 모자라면(아주 짧은 녹화) 0.5배로 한 번 더씩
        seg = min(dur, left * 0.5)
        segs.append((dur - seg, dur, 0.5, 1.0, True))
        left -= seg / 0.5
    return segs


def render(src: Path, p: dict, out: Path, style: str = "") -> float:
    """원본 → '최고의 순간' 세로 릴스. style: 'future'(미래 경기장) · 'stands'(관중석 의자). → 영상 길이(초)."""
    import os
    style = style or os.environ.get("TPL_CLIP_STYLE", "future")
    vw, vh, dur, has_a = probe(src)
    dur = min(dur or MAX_SEC, MAX_SEC)
    box = video_box(src, vw, vh, dur)                              # 화면 녹화면 영상 자리만 잘라 씀
    pre = f"crop={box[2]}:{box[3]}:{box[0]}:{box[1]}," if box else ""
    if box:
        vw, vh = box[2], box[3]
    band_h = min(BAND_MAXH, int(round(W * vh / vw / 2)) * 2)      # 가로 꽉 · 너무 높으면 가운데 잘라 띠 높이에 맞춤
    segs = segments(dur)
    ov, bg = out.with_name(out.stem + "_ov.png"), out.with_name(out.stem + "_bg.png")
    b1, b2 = out.with_name(out.stem + "_b1.png"), out.with_name(out.stem + "_b2.png")
    if style == "future":
        future_overlay(p, BAND_TOP + band_h).save(ov)
        future_bg(BAND_TOP + band_h).save(bg)
        future_band(p, band_h, False).save(b1)
        future_band(p, band_h, True).save(b2)
    else:
        _stands_assets(p, band_h, ov, bg, b1, b2)
    tmp = out.with_name(out.stem + ".tmp.mp4")
    fit = f"scale={W}:-2,crop={W}:{band_h},setsar=1"
    fade = ",fade=t=in:st=0:d=0.45:color=0x3CE6FF" if style == "future" else ""   # 전광판이 켜지듯(시안 빛에서 시작)
    return _encode(src, out, tmp, band_h, fade, segs, has_a, ov, bg, b1, b2, pre)


def _stands_assets(p, band_h, ov, bg, b1, b2):
    overlay(p).save(ov)
    sb = stadium_bg().convert("RGBA")                 # 영상 뒤 그림자·라임 빛(떠 있는 전광판처럼 입체감)
    from PIL import ImageFilter
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.rectangle([-20, BAND_TOP + 18, W + 20, BAND_TOP + band_h + 40], fill=(0, 0, 0, 230))
    ds.rectangle([0, BAND_TOP - 6, W, BAND_TOP + band_h + 6], outline=LIME + (120,), width=10)
    sb = Image.alpha_composite(sb, sh.filter(ImageFilter.GaussianBlur(22)))
    sb.convert("RGB").save(bg)
    band_overlay(p, band_h, False).save(b1)
    band_overlay(p, band_h, True).save(b2)
    fg = seats_fg(BAND_TOP + band_h)
    Image.alpha_composite(fg, overlay(p)).save(ov)          # 의자 위에 글자


def _encode(src, out, tmp, band_h, fade, segs, has_a, ov, bg, b1, b2, pre="") -> float:
    parts, vchain = [], ""
    for i, (t0, t1, sp, zm, rp) in enumerate(segs):
        zw = int(W * zm / 2) * 2
        fit = f"{pre}scale={zw}:-2,crop={W}:{band_h},setsar=1"
        vchain += (f"[0:v]trim={t0:.3f}:{t1:.3f},setpts=(PTS-STARTPTS)/{sp:.4f},{fit}[s{i}];"
                   f"[s{i}][{4 if rp else 3}:v]overlay=0:0:shortest=1{fade if i == 0 else ''}[c{i}];")
        parts.append(f"[c{i}]")
    vchain += "".join(parts) + f"concat=n={len(parts)}:v=1:a=0[clip];"
    total = sum((t1 - t0) / sp for t0, t1, sp, _, _ in segs)
    a0, a1 = segs[0][0], segs[0][1]
    fc = (vchain +
          f"[1:v][clip]overlay=0:{BAND_TOP}:eof_action=pass[v1];[v1][2:v]overlay=0:0,"
          f"trim=0:{total:.3f},fps={FPS},format=yuv420p[v]")
    if has_a:
        fc += f";[0:a]atrim={a0:.3f}:{a1:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={total:.3f}[a]"   # 원본 소리는 본 장면만
    cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-loop", "1", "-framerate", str(FPS), "-t", f"{total:.3f}", "-i", str(bg),
           "-loop", "1", "-t", f"{total:.3f}", "-i", str(ov), "-loop", "1", "-i", str(b1), "-loop", "1", "-i", str(b2),
           "-filter_complex", fc, "-map", "[v]"]
    cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "160k"] if has_a else []
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    for f in (ov, bg, b1, b2):
        f.unlink(missing_ok=True)
    if r.returncode != 0 or not tmp.exists():
        raise RuntimeError("영상 편집 실패(ffmpeg): " + r.stderr.strip()[-200:])
    tmp.replace(out)
    return total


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


def send(tok: str, chat: str, video: Path, post: str, no: int) -> bool:
    import requests
    with video.open("rb") as f:
        ok = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo",
                           data={"chat_id": chat, "supports_streaming": "true", "caption": "🎬 최고의 순간 완성 — 인스타 앱에서 곡만 붙이면 끝"},
                           files={"video": (video.name, f, "video/mp4")}, timeout=300).ok
    if ok:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": "📋 게시글(복사해서 쓰세요)\n\n" + post[:3900]}, timeout=30)
    return ok
