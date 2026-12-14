"""'댕무비' 릴스(2026-12-14 대표님 "텔레그램에 영상 첨부하면 너가 작업해서 텔레그램으로").

대표님이 클링 모션 컨트롤로 만든 강아지 패러디 영상을 개인 봇(@a0102_reels_bot)에 설명 '댕'과 함께 보내면
(인물이 둘이면 순서대로 두 개) → 마지막 영상 뒤 약 8분(또는 '댕 완성') → 이어 붙여 설이네 본계정(@ssehxn__) 릴스로 돌려보냄.
  · 위: 노란 테두리 '설이네 스튜디오' → '댕무비 <영화>' → 한 줄 훅(단어 하나 노랗게)
  · 가운데: 클링 영상(가로 1080 · 세로 900) — 소리는 클링 원본 소리 그대로
  · 아래: 대사 자막 → 설이 얼굴 프사 + '설이네 @ssehxn__' + '팔로우하고 다음 편 보기 ›' 시그니처
  · 끝 약 2초: 영상 어둡게 + 하트 + '팔로우 · 좋아요 · 공유는 / 사랑입니다 / 설이네 스튜디오 / @ssehxn__'
  · 인스타가 아이폰에서 양옆을 약 9%씩 잘라도 보이게 글자 폭 840px 안(2026-12-14 대표님 "짤리는거")
글(제목·훅·대사·게시글·해시태그 5개)은 그날 저녁 '댕무비 알림'이 today-pick 가지에 남긴 today_dang.json.
자막 시각은 영상 소리를 무료 음성 인식(faster-whisper · GitHub 에서 실행)으로 맞춤. 못 하면 대사를 고르게 나눔. 0원.
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import clip_reel as CR

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets" / "fonts" / "NotoSansCJKkr-Black.otf"
AVATAR = ROOT / "assets" / "seol_head.jpg"           # 설이 얼굴(점집 원본 · 대표님 "프사 강아지 얼굴 보이게")
W, H, FPS = 1080, 1920, 30
YEL, WHITE = (255, 230, 0), (255, 255, 255)
VID_TOP, VID_H = 430, 900
SUB_Y = VID_TOP + VID_H + 22
SAFE_W = 840                                         # 인스타 양옆 잘림 대비 글자 폭
END_SEC = 2.1                                        # 끝 홍보 화면 길이
WAIT_MIN = 8                                         # 마지막 영상 뒤 이만큼 더 안 오면 만듦
MAX_CLIPS = 4
HANDLE = "@ssehxn__"
TAGS = ["#댕무비", "#설이네", "#강아지릴스", "#패러디", "#웃긴영상"]
PICK_URL = "https://raw.githubusercontent.com/tpl-studio/tpl-chronicle/today-pick/today_dang.json"
DANG_RX = re.compile(r"^\s*댕(?:무비)?\b|^\s*댕\s*$")
GO_RX = re.compile(r"^\s*댕\s*(?:무비)?\s*(?:완성|만들어|끝|고)\s*[!.]*\s*$")
BAD = ["씨발", "시발", "새끼", "개새", "병신", "좆", "존나"]


# ── 받기
def is_dang(msg: dict) -> str:
    """설명이 '댕'으로 시작하는 영상이면 file_id, 아니면 ''."""
    t = (msg.get("caption") or msg.get("text") or "").strip()
    if not DANG_RX.match(t):
        return ""
    return CR.is_clip(msg)


def is_go(text: str) -> bool:
    return bool(GO_RX.match(text or ""))


def ready(st: dict, now_iso: str) -> bool:
    """대기 중인 댕무비 영상이 있고, '댕 완성'을 받았거나 마지막 영상 뒤 WAIT_MIN 분이 지났으면 True."""
    from datetime import datetime
    q = [x for x in st.get("dang", []) if x.get("status") == "new"]
    if not q:
        return False
    if st.get("dang_go") or len(q) >= MAX_CLIPS:
        return True
    try:
        last = max(datetime.fromisoformat(x["at"]) for x in q)
        return (datetime.fromisoformat(now_iso) - last).total_seconds() >= WAIT_MIN * 60
    except (KeyError, ValueError):
        return True


# ── 글
def today_dang(day: str, fetch=None) -> dict:
    """저녁 알림이 남긴 오늘 장면. 3일 안에 만든 것까지 씀(다음 날 만들어도 되게)."""
    try:
        raw = fetch() if fetch else urllib.request.urlopen(PICK_URL, timeout=20).read().decode("utf-8")
        p = json.loads(raw)
        gap = (date.fromisoformat(day) - date.fromisoformat(str(p.get("date", "")))).days
    except Exception:  # noqa: BLE001
        return {}
    return p if 0 <= gap <= 3 else {}


def mask(s: str) -> str:
    """욕설은 첫 글자를 × 로(대표님 친구 편 'ㅈ만한 ×끼야' 처럼). '좆' 한 글자는 'ㅈ'."""
    s = s.replace("좆", "ㅈ")
    for b in BAD:
        if len(b) > 1:
            s = s.replace(b, "×" + b[1:])
    return s


def five_tags(tags) -> list[str]:
    out = []
    for t in list(tags or []) + TAGS:
        t = "#" + re.sub(r"[#\s]", "", str(t))
        if len(t) > 1 and t not in out:
            out.append(t)
        if len(out) == 5:
            break
    return out


def plan(note: str, pick: dict) -> dict:
    """화면 글·게시글. note = 영상 설명에서 '댕' 뒤 글(예: '댕 타짜' → 영화 이름)."""
    note = re.sub(r"^\s*댕(?:무비)?\s*", "", note or "").strip()
    movie = (pick.get("movie") or note or "").strip()
    if note and pick.get("movie") and note not in pick["movie"] and pick["movie"] not in note:
        pick, movie = {}, note                         # 다른 영화를 보냄 → 그 이름만 씀
    title = f"댕무비 <{movie}>" if movie else "댕무비"
    hook = mask(pick.get("hook", "")).strip()
    yel = pick.get("hook_yellow", "") if pick.get("hook_yellow", "") in hook else ""
    tags = five_tags(pick.get("hashtags"))
    body = (pick.get("caption") or f"{hook or title} 🐶\n이 장면 아는 사람?\n\n다음 댕무비 뭐 찍을지 댓글로 영화 추천해 주세요 🎬\n"
            f"👉 {HANDLE} 팔로우하면 새 편").strip()
    if HANDLE not in body:
        body += f"\n👉 {HANDLE} 팔로우하면 새 편"
    lines = [mask(str(x)).strip() for x in pick.get("lines", []) if str(x).strip()]
    return {"movie": movie, "title": title, "hook": hook, "yellow": yel, "lines": lines, "tags": tags,
            "post": f"{body}\n\n{' '.join(tags)}"}


# ── 자막 시각
def transcribe(audio: Path) -> list[tuple[float, float, str]]:
    """무료 음성 인식(faster-whisper small · CPU). 실패하면 []."""
    try:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            subprocess.run(["python", "-m", "pip", "install", "-q", "faster-whisper>=1.0"], check=True, timeout=600)
            from faster_whisper import WhisperModel
        import os
        m = WhisperModel("small", device="cpu", compute_type="int8",
                         download_root=os.environ.get("TPL_WHISPER_DIR") or None)
        segs, _ = m.transcribe(str(audio), language="ko", vad_filter=True, beam_size=1)
        return [(float(s.start), float(s.end), s.text.strip()) for s in segs if s.text.strip()]
    except Exception as e:  # noqa: BLE001
        print(f"[댕무비] 음성 인식 못 함: {type(e).__name__}: {e}")
        return []


def timeline(lines: list[str], segs: list[tuple[float, float, str]], speech_end: float) -> list[tuple[float, float, str]]:
    """자막 (시작, 끝, 글). 대사 줄이 있으면 그 글을 쓰고 시각만 인식 결과로 맞춤."""
    segs = [(max(0.0, a), min(b, speech_end), t) for a, b, t in segs if a < speech_end]
    if not lines:
        out = [(a, b, mask(t)) for a, b, t in segs]
    elif segs and len(segs) == len(lines):
        out = [(a, b, l) for (a, b, _), l in zip(segs, lines)]
    else:
        spans = [(a, b) for a, b, _ in segs] or [(0.2, speech_end)]
        tot = sum(b - a for a, b in spans) or 1.0
        weights = [max(1, len(l.replace(" ", ""))) for l in lines]
        wsum = sum(weights)

        def at(frac: float) -> float:                    # 말하는 구간들을 이어 놓고 frac 지점의 실제 시각
            k = frac * tot
            for a, b in spans:
                if k <= b - a:
                    return a + k
                k -= b - a
            return spans[-1][1]
        out, acc = [], 0
        for l, w in zip(lines, weights):
            out.append((at(acc / wsum), at((acc + w) / wsum), l))
            acc += w
    fixed = []
    for i, (a, b, t) in enumerate(out):                 # 다음 자막까지 짧은 빈틈은 이어서 보여 줌
        nxt = out[i + 1][0] if i + 1 < len(out) else speech_end
        if nxt - b < 0.6:
            b = nxt
        if b - a >= 0.3:
            fixed.append((round(a, 2), round(min(b, speech_end), 2), t))
    return fixed


# ── 그림
def _font(px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), px)


def _fit(d, s, px, width):
    while d.textlength(s, font=_font(px)) > width and px > 30:
        px -= 4
    return _font(px)


def _center(d, y, s, f, fill, stroke=0):
    d.text(((W - d.textlength(s, font=f)) / 2, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))


def top_layer(p: dict) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fs, lab = _font(36), "설이네 스튜디오"
    lw = d.textlength(lab, font=fs)
    d.rounded_rectangle([(W - lw) / 2 - 26, 150, (W + lw) / 2 + 26, 206], radius=28, outline=YEL, width=3)
    _center(d, 154, lab, fs, YEL)
    _center(d, 222, p["title"], _fit(d, p["title"], 72, SAFE_W), WHITE)
    hook = p.get("hook") or ""
    if hook:
        f = _fit(d, hook, 96, SAFE_W)
        y = p.get("yellow") or ""
        parts = [(hook, WHITE)]
        if y:
            i = hook.index(y)
            parts = [(hook[:i], WHITE), (y, YEL), (hook[i + len(y):], WHITE)]
        x = (W - d.textlength(hook, font=f)) / 2
        for part, col in parts:
            d.text((x, 318), part, font=f, fill=col)
            x += d.textlength(part, font=f)
    # 시그니처(본계정 유입)
    sy = SUB_Y + 128
    f1, f2, f3 = _font(40), _font(34), _font(30)
    t1, t3 = "설이네", "팔로우하고 다음 편 보기 ›"
    wtxt = max(d.textlength(t1, font=f1) + 16 + d.textlength(HANDLE, font=f2), d.textlength(t3, font=f3))
    x0 = (W - (96 + 24 + wtxt + 56)) / 2
    d.rounded_rectangle([x0, sy, W - x0, sy + 120], radius=60, fill=(0, 0, 0, 170), outline=YEL, width=3)
    av = Image.open(AVATAR).convert("RGB")
    k = av.width / 512                                  # 512px 원본 기준 얼굴 자리(귀·눈·코가 다 보이게)
    av = av.crop((int(40 * k), int(20 * k), int(472 * k), int(452 * k))).resize((96, 96))
    m = Image.new("L", (96, 96), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 95, 95], fill=255)
    img.paste(av, (int(x0 + 14), sy + 12), m)
    d.ellipse([x0 + 12, sy + 10, x0 + 112, sy + 110], outline=YEL, width=3)
    tx = x0 + 128
    d.text((tx, sy + 10), t1, font=f1, fill=WHITE)
    d.text((tx + d.textlength(t1, font=f1) + 16, sy + 16), HANDLE, font=f2, fill=YEL)
    d.text((tx, sy + 64), t3, font=f3, fill=(225, 225, 225))
    return img


def sub_layer(text: str) -> Image.Image:
    im = Image.new("RGBA", (W, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _center(d, 10, text, _fit(d, text, 74, SAFE_W - 20), WHITE, stroke=5)
    return im


def end_layer() -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, VID_TOP, W, VID_TOP + VID_H], fill=(0, 0, 0, 170))
    cx, cy, r = W / 2, VID_TOP + 250, 70
    d.ellipse([cx - r, cy - r, cx, cy], fill=(255, 70, 90))
    d.ellipse([cx, cy - r, cx + r, cy], fill=(255, 70, 90))
    d.polygon([(cx - r, cy - r * 0.45), (cx + r, cy - r * 0.45), (cx, cy + r * 0.95)], fill=(255, 70, 90))
    _center(d, VID_TOP + 360, "팔로우 · 좋아요 · 공유는", _font(74), WHITE, stroke=4)
    _center(d, VID_TOP + 460, "사랑입니다", _font(96), YEL, stroke=4)
    _center(d, VID_TOP + 610, "설이네 스튜디오", _font(54), WHITE, stroke=3)
    _center(d, VID_TOP + 690, HANDLE, _font(50), YEL, stroke=3)
    return im


# ── 만들기
def render(clips: list[Path], p: dict, out: Path, segs=None) -> float:
    """clips 를 순서대로 이어 붙여 릴스로. segs=None 이면 음성 인식으로 자막 시각을 맞춤. 길이(초) 돌려줌."""
    ff = CR._ffmpeg()
    tmp = out.parent / "dang_work"
    tmp.mkdir(parents=True, exist_ok=True)
    infos = [CR.probe(c) for c in clips]
    total = sum(i[2] for i in infos)
    if total <= 0:
        raise RuntimeError("영상 길이를 못 읽음")
    # 이어 붙인 소리(음성 인식용 + 최종)
    inputs, fc = [], ""
    for c in clips:
        inputs += ["-i", str(c)]
    n = len(clips)
    for k, (_, _, dur, has_a) in enumerate(infos):
        fc += (f"[{k}:v]scale={W}:{VID_H}:force_original_aspect_ratio=increase,crop={W}:{VID_H}:(iw-{W})/2:(ih-{VID_H})*0.06,"
               f"setsar=1,fps={FPS},trim=duration={dur:.3f},setpts=PTS-STARTPTS[v{k}];")
        fc += (f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=duration={dur:.3f},asetpts=PTS-STARTPTS[a{k}];" if has_a
               else f"anullsrc=r=44100:cl=stereo,atrim=duration={dur:.3f}[a{k}];")
    fc += "".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[clip][aud]"
    joined = tmp / "joined.mp4"
    r = subprocess.run([ff, "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[clip]", "-map", "[aud]",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "aac", "-b:a", "192k", str(joined)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("영상 잇기 실패: " + r.stderr[-200:])
    end_at = max(1.0, total - END_SEC)
    if segs is None:
        wav = tmp / "a.wav"
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(joined), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=False)
        segs = transcribe(wav) if wav.exists() else []
    subs = timeline(p.get("lines") or [], segs, end_at)
    top_layer(p).save(tmp / "top.png")
    end_layer().save(tmp / "end.png")
    ins = ["-i", str(joined), "-f", "lavfi", "-t", f"{total:.2f}", "-i", f"color=c=black:s={W}x{H}:r={FPS}",
           "-loop", "1", "-i", str(tmp / "top.png"), "-loop", "1", "-i", str(tmp / "end.png")]
    for i, (_, _, s) in enumerate(subs):
        sub_layer(s).save(tmp / f"sub{i}.png")
        ins += ["-loop", "1", "-i", str(tmp / f"sub{i}.png")]
    g = f"[1:v][0:v]overlay=0:{VID_TOP}[b0];[b0][2:v]overlay=0:0:shortest=1[b1]"
    last = "b1"
    for i, (a, b, _) in enumerate(subs):
        g += f";[{last}][{4 + i}:v]overlay=0:{SUB_Y}:enable='between(t,{a:.2f},{b:.2f})'[s{i}]"
        last = f"s{i}"
    g += f";[{last}][3:v]overlay=0:0:enable='gte(t,{end_at:.2f})',format=yuv420p[v]"
    part = out.with_name(out.stem + ".part.mp4")
    r = subprocess.run([ff, "-y", "-loglevel", "error", *ins, "-filter_complex", g, "-map", "[v]", "-map", "0:a",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "copy", "-t", f"{total:.2f}",
                        "-movflags", "+faststart", str(part)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("릴스 만들기 실패: " + r.stderr[-200:])
    part.replace(out)
    p["subs"] = subs
    return total


def send(tok: str, chat: str, video: Path, post: str) -> bool:
    import requests
    with video.open("rb") as f:
        ok = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo",
                           data={"chat_id": chat, "supports_streaming": "true",
                                 "caption": "🐶 댕무비 완성 — 자막·설이네 시그니처 넣었어요. 고칠 곳은 대화로 알려 주세요"},
                           files={"video": (video.name, f, "video/mp4")}, timeout=300).ok
    if ok:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": "📋 게시글(복사해서 쓰세요)\n\n" + post[:3900]}, timeout=30)
    return ok
