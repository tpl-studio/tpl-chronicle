"""기사 릴스(2026-12-06 대표님) — 대표님이 개인 봇에 보낸 기사(링크·캡처)로 10~12초 '썸네일 + 글자' 소식 릴스.

  0~3초    표지 그림(Gemini 1장 · 약 57원) + 큰 제목
  3~9.6초  핵심 3줄을 한 줄씩(2.2초) — 표지를 흐리게 깐 배경
  9.6~12초 TPL SPORTS 마무리 + 출처
글(제목·3줄·게시글)은 Groq 무료 → 안 되면 Gemini 글(싼 모델). 숫자는 기사에 실제로 있는 것만(없으면 그 줄을 뺌).
하루 3편(대표님 '하루 세 개씩') · 소리 없음(인스타 앱에서 곡을 붙임 — 추천 곡은 함께 보냄).
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import art

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets" / "fonts" / "BlackHanSans-Regular.ttf"
W, H, FPS = 1080, 1920, 30
DAILY_MAX = 3
GOLD, WHITE, GREY, BLACK = (232, 190, 92), (255, 255, 255), (190, 196, 210), (8, 10, 18)
T_COVER, T_LINE, T_END = 3.0, 2.2, 2.4

SYS = ("너는 한국 축구 SNS 'TPL'의 릴스 편집자다. 기사에 적힌 사실만 쓴다. 지어내지 않는다. "
       "배당·베팅·도박을 떠올리게 하는 말은 쓰지 않는다. JSON 만 답한다.")
PROMPT = """아래 기사로 10초짜리 소식 릴스 글을 만든다.
JSON:
{{"headline": "화면 첫 제목(한국어 8~16자, 핵심 사건)",
 "lines": ["핵심 사실 1(한국어 18자 이내)", "핵심 사실 2", "핵심 사실 3"],
 "subject_en": "표지 그림용 영어 묘사: 종목·선수 역할·팀 유니폼 색·동작(실제 인물 이름 쓰지 말 것)",
 "concept_en": "표지 배경 분위기 영어 한 줄(경기장·조명·날씨)",
 "caption": "인스타 게시글 2~3문장(한국어, 사실만, 과장 없이)",
 "hashtags": ["#해시태그 정확히 5개"]}}
규칙: 숫자·날짜·점수는 기사에 있는 것만. 추측·루머는 '보도에 따르면'처럼 밝힌다.

[기사 제목] {title}
[매체] {outlet}
[본문]
{text}"""


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), size)


def _nums(s: str) -> list[str]:
    return re.findall(r"\d+(?:[.,:]\d+)?", s or "")


def grounded(line: str, text: str) -> bool:
    """줄에 나온 숫자가 기사(제목·본문)에 모두 있으면 True(숫자 없는 줄은 True)."""
    flat = re.sub(r"\s+", "", text or "")
    return all(n in flat for n in _nums(line))


def write(a: dict, meter: art.Meter, log=print) -> dict:
    p = PROMPT.format(title=a.get("title", ""), outlet=a.get("outlet", ""), text=(a.get("text") or "")[:3500])
    try:
        w = art.groq_json(SYS, p, "기사 릴스 글(Groq)")
    except Exception as e:  # noqa: BLE001
        log(f"  [기사 릴스] Groq 실패({type(e).__name__}) → Gemini 글")
        w = art.ask_json(SYS, p, meter, "기사 릴스 글", temperature=0.4)
    src = f"{a.get('title', '')} {a.get('text', '')}"
    head = re.sub(r"\s+", " ", str(w.get("headline") or a.get("title") or "")).strip()[:18]
    if not grounded(head, src):
        head = re.sub(r"\d+(?:[.,:]\d+)?", "", head).strip() or "오늘의 소식"
    lines = [re.sub(r"\s+", " ", str(x)).strip()[:22] for x in (w.get("lines") or []) if str(x).strip()]
    dropped = [x for x in lines if not grounded(x, src)]
    lines = [x for x in lines if grounded(x, src)][:3]
    if dropped:
        log(f"  [기사 릴스] 기사에 없는 숫자라 뺀 줄: {dropped}")
    if not lines:
        raise RuntimeError("기사에서 확인되는 핵심 문장을 만들지 못했어요")
    tags = [t if str(t).startswith("#") else f"#{t}" for t in (w.get("hashtags") or []) if str(t).strip()]
    tags = (tags + ["#TPL", "#해외축구", "#축구", "#축구소식", "#스포츠"])
    tags = list(dict.fromkeys(tags))[:5]                                  # 해시태그 정확히 5개
    return {"headline": head, "lines": lines, "subject_en": str(w.get("subject_en") or "a professional footballer"),
            "concept_en": str(w.get("concept_en") or "night stadium under floodlights"),
            "caption": str(w.get("caption") or "").strip(), "hashtags": tags,
            "outlet": a.get("outlet", ""), "url": a.get("url", "")}


# ── 그리기
def _wrap(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    out, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > maxw and cur:
            sp = cur.rfind(" ")
            if sp > 0:
                out.append(cur[:sp])
                cur = cur[sp + 1:] + ch
            else:
                out.append(cur)
                cur = ch
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def _fit(d, text, maxw, big, small, max_lines=2):
    for size in range(big, small - 1, -6):
        f = _font(size)
        ls = _wrap(d, text, f, maxw)
        if len(ls) <= max_lines:
            return f, ls
    f = _font(small)
    return f, _wrap(d, text, f, maxw)[:max_lines]


def _shade(img: Image.Image, top: int, alpha: int) -> Image.Image:
    g = Image.new("L", (1, H))
    for y in range(H):
        g.putpixel((0, y), int(alpha * max(0.0, (y - top) / (H - top))) if y > top else 0)
    black = Image.new("RGB", (W, H), BLACK)
    img = img.copy()
    img.paste(black, (0, 0), g.resize((W, H)))
    return img


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def frames(cover: Image.Image, w: dict):
    """(초, 그림) 를 차례로 — 30fps. 글자는 세로 55~65% 둘레 · 아래 25% 비움 · 양옆 8%."""
    M = int(W * 0.08)
    base = cover.convert("RGB").resize((W, H))
    blur = _shade(base.filter(ImageFilter.GaussianBlur(28)), 0, 150)
    blur = Image.blend(blur, Image.new("RGB", (W, H), BLACK), 0.35)
    lines = w["lines"]
    total = T_COVER + T_LINE * len(lines) + T_END
    n = int(round(total * FPS))
    cover_d = _shade(base, int(H * 0.40), 235)
    for i in range(n):
        t = i / FPS
        if t < T_COVER:                                    # 표지 + 제목(천천히 확대)
            z = 1.0 + 0.06 * (t / T_COVER)
            cw, ch = int(W * z), int(H * z)
            img = cover_d.resize((cw, ch)).crop(((cw - W) // 2, (ch - H) // 2, (cw - W) // 2 + W, (ch - H) // 2 + H))
            d = ImageDraw.Draw(img)
            p = _ease(t / 0.45)
            d.text((M, 140), "TPL SPORTS", font=_font(46), fill=GOLD)
            if w.get("outlet"):
                d.text((M, 200), f"{w['outlet']} 보도", font=_font(34), fill=GREY)
            f, ls = _fit(d, w["headline"], W - 2 * M, 130, 84)
            lh = int(f.size * 1.18)
            y = int(H * 0.60) - lh * len(ls) // 2 + int((1 - p) * 50)
            for k, s in enumerate(ls):
                col = GOLD if k == len(ls) - 1 else WHITE
                d.text((M, y + k * lh), s, font=f, fill=tuple(int(c * p) for c in col))
            yield img
            continue
        t2 = t - T_COVER
        k = int(t2 // T_LINE)
        if k < len(lines):                                 # 핵심 줄 하나씩
            lt = t2 - k * T_LINE
            img = blur.copy()
            d = ImageDraw.Draw(img)
            p = _ease(lt / 0.35) * (_ease((T_LINE - lt) / 0.2) if lt > T_LINE - 0.2 else 1)
            d.text((M, 140), "TPL SPORTS", font=_font(46), fill=GOLD)
            d.text((M, int(H * 0.47)), f"{k + 1} / {len(lines)}", font=_font(44), fill=tuple(int(c * p) for c in GOLD))
            f, ls = _fit(d, lines[k], W - 2 * M, 110, 72)
            lh = int(f.size * 1.2)
            y = int(H * 0.55) + int((1 - p) * 40)
            for j, s in enumerate(ls):
                d.text((M, y + j * lh), s, font=f, fill=tuple(int(c * p) for c in WHITE))
            d.rectangle([M, y + lh * len(ls) + 24, M + int(220 * p), y + lh * len(ls) + 34], fill=GOLD)
            yield img
            continue
        lt = t2 - len(lines) * T_LINE                       # 마무리
        img = blur.copy()
        d = ImageDraw.Draw(img)
        p = _ease(lt / 0.4)
        f = _font(150)
        s = "TPL SPORTS"
        d.text(((W - d.textlength(s, font=f)) / 2, int(H * 0.50)), s, font=f, fill=tuple(int(c * p) for c in GOLD))
        if w.get("outlet"):
            s2 = f"출처: {w['outlet']}"
            f2 = _font(40)
            d.text(((W - d.textlength(s2, font=f2)) / 2, int(H * 0.50) + 190), s2, font=f2, fill=tuple(int(c * p) for c in GREY))
        f3 = _font(28)
        d.text((W - M - d.textlength("AI 생성 이미지", font=f3), H - int(H * 0.27)), "AI 생성 이미지", font=f3, fill=(150, 150, 160))
        yield img


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def render(cover_png: bytes | Path, w: dict, out: Path) -> float:
    """→ 영상 길이(초). 임시 이름으로 만든 뒤 성공하면 이름을 바꿈."""
    import io
    cover = Image.open(cover_png if isinstance(cover_png, Path) else io.BytesIO(cover_png))
    tmp = out.with_name(out.stem + ".tmp.mp4")
    p = subprocess.Popen([_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    n = 0
    for img in frames(cover, w):
        p.stdin.write(img.convert("RGB").tobytes())
        n += 1
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("영상 만들기 실패(ffmpeg)")
    tmp.replace(out)
    return n / FPS


def caption(w: dict, songs: list[str]) -> str:
    body = [w["headline"], ""] + [f"· {x}" for x in w["lines"]]
    if w.get("caption"):
        body += ["", w["caption"]]
    if w.get("outlet"):
        body += ["", f"출처: {w['outlet']}" + (f" {w['url']}" if w.get("url") else "")]
    body += ["", " ".join(w["hashtags"])]
    if songs:
        body += ["", "🎵 추천 곡(인스타 앱에서 붙이기): " + " / ".join(songs)]
    return "\n".join(body)


def make(a: dict, out_dir: Path, meter: art.Meter, log=print) -> dict:
    """기사 → (글 · 표지 · 영상). 표지 그림이 안 되면 어두운 기본 배경으로라도 만듦."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w = write(a, meter, log)
    try:
        png = art.image(art.image_prompt(w["subject_en"], w["concept_en"]), meter, "기사 릴스 표지")
    except Exception as e:  # noqa: BLE001
        log(f"  [기사 릴스] 표지 그림 실패({type(e).__name__}: {str(e)[:80]}) → 기본 배경")
        im = Image.new("RGB", (W, H), (14, 20, 44))
        import io
        b = io.BytesIO()
        im.save(b, "PNG")
        png = b.getvalue()
    (out_dir / "cover.png").write_bytes(png)
    vid = out_dir / "news_reel.mp4"
    sec = render(png, w, vid)
    (out_dir / "write.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"video": vid, "cover": out_dir / "cover.png", "w": w, "sec": round(sec, 1)}
