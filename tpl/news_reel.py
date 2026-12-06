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

SYS = ("너는 한국 축구 SNS 'TPL'의 릴스 편집자다. 기사에 적힌 사실만 쓴다. 지어내지 않는다. "
       "배당·베팅·도박을 떠올리게 하는 말은 쓰지 않는다. JSON 만 답한다.")
PROMPT = """아래 기사로 10초짜리 소식 릴스 글을 만든다.
JSON:
{{"headline": "화면 첫 제목(한국어 8~16자, 핵심 사건)",
 "badge": "오피셜 · 속보 · HERE WE GO · 이적설 · 경기 결과 · 충격 · 감동 중 하나(기사 내용에 맞게 · 사연·추모·눈물·작별은 감동)",
 "key": "제목 속 가장 센 단어 하나(금색 박스로 강조)",
 "lines": ["이야기 순서대로 정확히 4줄: ① 배경(무슨 상황이었나) ② 사건(무슨 일이 있었나) ③ 사연·한마디(기사 속 본인 말이면 짧게 따옴) ④ 의미·반응 — 줄마다 한국어 22자 이내"],
 "player_en": "기사 주인공 선수 영어 이름(한 명일 때만 · 감독·구단 소식이면 빈칸)",
 "team_en": "그 선수가 지금 뛰는 팀 영어 이름(기사에 있으면)",
 "scenes_en": ["줄마다 그 줄을 상징하는 사람 얼굴 없는 장면(영어 15단어 이내, 예: net bulging after a late winner under floodlights) — lines 와 같은 개수"],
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
    head = re.sub(r"\s+", " ", str(w.get("headline") or a.get("title") or "")).strip()
    if len(head) > 18:                                       # 글자 수로 중간에 자르지 않고 단어 단위로(12-06 '…후 골키퍼' 잘림)
        cut = head[:18].rfind(" ")
        head = head[:cut] if cut >= 8 else head[:18]
    if not grounded(head, src):
        head = re.sub(r"\d+(?:[.,:]\d+)?", "", head).strip() or "오늘의 소식"
    lines = [re.sub(r"\s+", " ", str(x)).strip()[:26] for x in (w.get("lines") or []) if str(x).strip()]
    dropped = [x for x in lines if not grounded(x, src)]
    lines = [x for x in lines if grounded(x, src)][:4]   # 2026-12-06 대표님: 사연이 보이게 4줄 · 15초
    if dropped:
        log(f"  [기사 릴스] 기사에 없는 숫자라 뺀 줄: {dropped}")
    if not lines:
        raise RuntimeError("기사에서 확인되는 핵심 문장을 만들지 못했어요")
    tags = [t if str(t).startswith("#") else f"#{t}" for t in (w.get("hashtags") or []) if str(t).strip()]
    tags = (tags + ["#TPL", "#해외축구", "#축구", "#축구소식", "#스포츠"])
    tags = list(dict.fromkeys(tags))[:5]                                  # 해시태그 정확히 5개
    badge = str(w.get("badge") or "속보").strip()
    badge = badge if badge in ("오피셜", "속보", "HERE WE GO", "이적설", "경기 결과", "충격", "감동") else "속보"
    key = str(w.get("key") or "").strip()
    key = key if key and key in head else ""
    sc = [str(x) for x in (w.get("scenes_en") or [])]
    sc = sc + [""] * max(0, len(lines) - len(sc))
    return {"headline": head, "lines": lines, "badge": badge, "key": key, "scenes_en": sc[:len(lines)],
            "player_en": str(w.get("player_en") or "").strip()[:40], "team_en": str(w.get("team_en") or "").strip()[:40], "subject_en": str(w.get("subject_en") or "a professional footballer"),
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


RED = (226, 38, 38)
BEAT = 0.5                                             # 컷은 0.5초 단위(120 BPM 펑크 비트에 맞음)
XF = 0.3                                               # 장면 사이 겹쳐 넘어가는 시간(번쩍임 대신 · 12-06)
TOTAL = 15.0                                           # 2026-12-06 대표님: 15초(사연이 보이고 글 읽을 시간)
T_COVER, T_END = 4.0, 2.0                              # 도입(썸네일) 4초 — 0.6초 안에 얼굴·배지·제목이 다 보이고 3.4초는 천천히 읽는 시간(12-06 대표님 '썸네일이 중요') · 끝 2초


def line_secs(n_lines: int) -> float:
    """줄 하나 길이 — 15초에 맞춤(4줄이면 2.25초)."""
    return round(((TOTAL - T_COVER - T_END) / max(1, n_lines)) * 4) / 4   # 0.25초(반 박자) 단위 · 4줄이면 2.25초


def end_secs(n_lines: int) -> float:
    return TOTAL - T_COVER - line_secs(n_lines) * n_lines
NUM_RX = re.compile(r"\d+(?:[.,:\-]\d+)?\s*(?:억|만|골|위|경기|년|분|%|유로|파운드|호골|번째|개|번|회|명|도움|세)?")


def _cover_fit(img: Image.Image) -> Image.Image:
    img = img.convert("RGB")
    r = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1))
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))


def _zoom(img: Image.Image, z: float, dx: float = 0, dy: float = 0) -> Image.Image:
    cw, ch = int(W * z), int(H * z)
    big = img.resize((cw, ch))
    x = int((cw - W) / 2 + dx)
    y = int((ch - H) / 2 + dy)
    x, y = max(0, min(cw - W, x)), max(0, min(ch - H, y))
    return big.crop((x, y, x + W, y + H))


def _flash(img: Image.Image, a: float) -> Image.Image:
    return Image.blend(img, Image.new("RGB", (W, H), WHITE), max(0.0, min(1.0, a))) if a > 0 else img


def _badge(d: ImageDraw.ImageDraw, text: str, x: int, y: int, p: float) -> None:
    f = _font(58)
    tw = d.textlength(text, font=f)
    xo = int(x - (1 - p) * 400)
    d.rectangle([xo, y, xo + tw + 44, y + 84], fill=RED)
    d.text((xo + 22, y + 8), text, font=f, fill=WHITE)


def frames(cover: Image.Image, w: dict, scenes: list | None = None):
    """(그림) 를 차례로 — 30fps · 약 8초.
    0~2초 표지: 쾅 줌인 + 번쩍 + 빨간 배지 + 제목 한 글자씩 · 핵심 단어 금색 박스
    줄마다 1.5초: 장면(FLUX) 위 큰 숫자 + 한 줄 쾅(흔들림) · 컷마다 번쩍
    끝 1.5초: 표지로 돌아와 TPL SPORTS(처음과 이어져 다시 보게)
    글자는 세로 45~70% · 아래 25% 비움 · 양옆 8%."""
    M = int(W * 0.08)
    base = _cover_fit(cover)
    cover_d = _shade(base, int(H * 0.35), 245)
    lines = w["lines"]
    bgs = []
    for k in range(len(lines)):
        sc = (scenes or [None] * len(lines))[k] if scenes and k < len(scenes) else None
        b = _cover_fit(sc) if sc is not None else base.filter(ImageFilter.GaussianBlur(26))
        bgs.append(Image.blend(_shade(b, int(H * 0.25), 235), Image.new("RGB", (W, H), BLACK), 0.30))
    T_LINE = line_secs(len(lines))
    t_end = end_secs(len(lines))
    total = T_COVER + T_LINE * len(lines) + t_end
    n = int(round(total * FPS))
    head = w["headline"]
    key = w.get("key") or ""
    for i in range(n):
        t = i / FPS
        if t < T_COVER:
            z = 1.28 - 0.22 * _ease(t / 0.35) - 0.04 * (t / T_COVER)          # 쾅 줌인 뒤 천천히
            img = _zoom(cover_d, z)                                              # 번쩍임 없음(12-06 대표님 '눈부심')
            d = ImageDraw.Draw(img)
            _badge(d, w.get("badge", "속보"), M, 150, _ease(t / 0.25))
            if w.get("outlet"):
                d.text((M, 250), f"{w['outlet']} 보도", font=_font(34), fill=GREY)
            f, ls = _fit(d, head, W - 2 * M, 140, 90)
            lh = int(f.size * 1.16)
            y0 = int(H * 0.56) - lh * len(ls) // 2
            shown = int(len(head) * _ease((t - 0.10) / 0.45)) if t > 0.10 else len(head) * 0   # 한 글자씩(0.6초 안에 다 보임 → 나머지는 읽는 시간)
            cnt = 0
            for r_, s_ in enumerate(ls):
                x = M
                y = y0 + r_ * lh
                kpos = s_.find(key) if key else -1
                if kpos >= 0 and shown >= cnt + kpos + len(key):
                    kx = M + d.textlength(s_[:kpos], font=f)
                    bx = d.textbbox((kx, y), key, font=f)            # 실제 글자 테두리에 딱 맞게(12-06 대표님 '칼각')
                    px = py = max(6, f.size // 14)                    # 위·아래·좌·우 같은 여백
                    d.rectangle([bx[0] - px, bx[1] - py, bx[2] + px, bx[3] + py], fill=GOLD)
                for ci, ch in enumerate(s_):
                    if cnt >= shown:
                        break
                    inkey = kpos >= 0 and kpos <= ci < kpos + len(key)
                    d.text((x, y), ch, font=f, fill=BLACK if inkey else WHITE)
                    x += d.textlength(ch, font=f)
                    cnt += 1
                cnt += 1
            yield img
            continue
        t2 = t - T_COVER
        k = int(t2 // T_LINE)
        if k < len(lines):
            lt = t2 - k * T_LINE
            img = _zoom(bgs[k], 1.10 - 0.08 * (lt / T_LINE))
            if lt < XF:                                                          # 자연스럽게 겹쳐 넘어가기(0.3초)
                prev = _zoom(cover_d, 1.02) if k == 0 else _zoom(bgs[k - 1], 1.02)
                img = Image.blend(prev, img, _ease(lt / XF))
            d = ImageDraw.Draw(img)
            shake = int(6 * (1 - lt / 0.18)) * (1 if i % 2 else -1) if lt < 0.18 else 0
            p = _ease(lt / 0.16)
            d.text((M, 150), "TPL SPORTS", font=_font(46), fill=GOLD)
            d.text((W - M - d.textlength(f"{k + 1}/{len(lines)}", font=_font(46)), 150), f"{k + 1}/{len(lines)}", font=_font(46), fill=WHITE)
            line = lines[k]
            m = NUM_RX.search(line)
            ytxt = int(H * 0.58)
            if m and m.group(0).strip():                                         # 숫자는 화면 절반 크기로
                num = m.group(0).strip()
                fn = _font(int(300 if len(num) <= 4 else 220 if len(num) <= 7 else 160))
                sc_ = 1.35 - 0.35 * p
                fn2 = _font(max(40, int(fn.size * sc_)))
                d.text((M + shake, int(H * 0.30)), num, font=fn2, fill=GOLD)
                ytxt = int(H * 0.30) + int(fn.size * 1.05)
            f, ls = _fit(d, line, W - 2 * M, 104, 70, max_lines=3)   # 줄이 길어도 글자가 잘리지 않게 3줄까지
            lh = int(f.size * 1.18)
            fs = _font(max(30, int(f.size * (1.3 - 0.3 * p))))
            for j_, s_ in enumerate(ls):
                d.text((M + shake, min(ytxt, int(H * 0.70) - lh * len(ls)) + j_ * lh), s_, font=fs, fill=WHITE)
            yield img
            continue
        lt = t2 - len(lines) * T_LINE                                            # 끝: 표지로(처음과 이어짐)
        img = _zoom(cover_d, 1.06 + 0.04 * (lt / t_end))
        if lt < XF:
            img = Image.blend(_zoom(bgs[-1], 1.02), img, _ease(lt / XF))
        d = ImageDraw.Draw(img)
        p = _ease(lt / 0.3)
        f = _font(150)
        s1 = "TPL SPORTS"
        d.text(((W - d.textlength(s1, font=f)) / 2, int(H * 0.50) - int((1 - p) * 60)), s1, font=f, fill=GOLD)
        s2 = "팔로우하고 먼저 받아보기"
        f2 = _font(48)
        d.text(((W - d.textlength(s2, font=f2)) / 2, int(H * 0.50) + 180), s2, font=f2, fill=tuple(int(c * p) for c in WHITE))
        if w.get("outlet"):
            s3 = f"출처: {w['outlet']}"
            f3 = _font(34)
            d.text(((W - d.textlength(s3, font=f3)) / 2, int(H * 0.50) + 250), s3, font=f3, fill=GREY)
        f4 = _font(28)
        lab = "AI 재현 이미지" if w.get("player_en") else "AI 생성 이미지"
        d.text((W - M - d.textlength(lab, font=f4), H - int(H * 0.27)), lab, font=f4, fill=(150, 150, 160))
        yield img


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def render(cover_png: bytes | Path, w: dict, out: Path, scenes: list | None = None) -> float:
    """→ 영상 길이(초). 임시 이름으로 만든 뒤 성공하면 이름을 바꿈."""
    import io
    cover = Image.open(cover_png if isinstance(cover_png, Path) else io.BytesIO(cover_png))
    tmp = out.with_name(out.stem + ".tmp.mp4")
    p = subprocess.Popen([_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    n = 0
    for img in frames(cover, w, scenes):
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


NO_TEXT = ("Strictly no text, no letters, no numbers, no logos, no crests, no badges, no sponsor marks, no watermarks; "
           "kits are plain team colours.")


def cover_prompt(w: dict) -> str:
    """표지: 기사 주인공 선수가 있으면 그 선수 모습(AI 재현 · 카드뉴스 표지와 같은 방식), 없으면 가상 인물."""
    if w.get("player_en"):
        team = f" in plain {w['team_en']} home colours" if w.get("team_en") else ""
        return ("Vertical 9:16 photorealistic cinematic sports news poster, dramatic floodlight rim light, high detail. "
                f"Main subject: the professional footballer {w['player_en']}{team}, as he looks today, intense emotional expression "
                f"({w['subject_en']}). The face and upper body are large in the top 55% of the frame, fully inside the frame. "
                f"Background: {w['concept_en']}, shallow depth of field. The bottom 30% is darker and low-detail. " + NO_TEXT)
    return art.image_prompt(w["subject_en"], w["concept_en"])


def flux(prompt: str, log=print) -> bytes | None:
    """장면 그림 — Cloudflare FLUX(무료 한도 · 0원). 실패하면 None(흐린 표지로 대신)."""
    import base64
    import os
    import requests
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip(), os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not acc or not tok:
        return None
    try:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                          headers={"Authorization": f"Bearer {tok}"}, json={"prompt": prompt[:2000], "steps": 6}, timeout=120)
        img = ((r.json() or {}).get("result") or {}).get("image") if r.status_code == 200 else None
        if img:
            return base64.b64decode(img)
        log(f"  [기사 릴스] FLUX 장면 실패 HTTP {r.status_code}")
    except Exception as e:  # noqa: BLE001
        log(f"  [기사 릴스] FLUX 장면 실패 {type(e).__name__}")
    return None


def make(a: dict, out_dir: Path, meter: art.Meter, log=print) -> dict:
    """기사 → (글 · 표지 Gemini 1장 · 장면 FLUX 줄마다 · 영상). 그림이 안 되면 흐린 표지·기본 배경으로라도 만듦."""
    import io
    out_dir.mkdir(parents=True, exist_ok=True)
    w = write(a, meter, log)
    png = None
    for pr in ([cover_prompt(w)] + ([art.image_prompt(w["subject_en"], w["concept_en"])] if w.get("player_en") else []))[:2]:
        try:
            png = art.image(pr, meter, "기사 릴스 표지")
            break
        except Exception as e:  # noqa: BLE001
            log(f"  [기사 릴스] 표지 그림 실패({type(e).__name__}: {str(e)[:80]})")
            if "상한" in str(e) or type(e).__name__ == "PerVideoCap":
                break
    if png is None:
        w["player_en"] = ""
        b = io.BytesIO()
        Image.new("RGB", (W, H), (14, 20, 44)).save(b, "PNG")
        png = b.getvalue()
    (out_dir / "cover.png").write_bytes(png)
    scenes = []
    for k, sc in enumerate(w.get("scenes_en") or []):
        raw = flux("Vertical cinematic photorealistic football scene, no people's faces visible, dramatic stadium light, "
                   f"{sc or w['concept_en']}. " + NO_TEXT, log) if sc or w.get("concept_en") else None
        if raw:
            (out_dir / f"scene{k + 1}.png").write_bytes(raw)
            scenes.append(Image.open(io.BytesIO(raw)))
        else:
            scenes.append(None)
    vid = out_dir / "news_reel.mp4"
    sec = render(png, w, vid, scenes if any(x is not None for x in scenes) else None)
    (out_dir / "write.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"video": vid, "cover": out_dir / "cover.png", "w": w, "sec": round(sec, 1)}
