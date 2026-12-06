"""기사 릴스(2026-12-06 대표님) — 네트워크·API 없음.  python tests/test_news_reel.py"""
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from PIL import Image  # noqa: E402

from tpl import art, news_reel as NR  # noqa: E402

fails = []


def check(cond, msg):
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


A = {"title": "손흥민, 후반 33분 결승골… LAFC 2-1 승리", "outlet": "인터풋볼", "url": "https://x/1",
     "text": "손흥민이 후반 33분 결승골을 넣으며 LAFC가 2-1로 이겼다. 시즌 10호골이다."}
art.groq_json = lambda s, p, what="": {"headline": "손흥민 시즌 10호골", "lines": ["후반 33분 결승골", "LAFC 2-1 승리", "시즌 12호골 신기록"],
                                       "subject_en": "a footballer in black and gold kit celebrating", "concept_en": "night stadium",
                                       "caption": "손흥민이 결승골을 넣었다.", "hashtags": ["#손흥민", "#LAFC"]}
w = NR.write(A, art.Meter(cap=150))
check(w["headline"] == "손흥민 시즌 10호골", "제목")
check(w["lines"] == ["후반 33분 결승골", "LAFC 2-1 승리"], "기사에 없는 숫자(12호골) 줄은 뺌")
check(len(w["hashtags"]) == 5 and w["hashtags"][:2] == ["#손흥민", "#LAFC"], "해시태그 정확히 5개")

b = io.BytesIO()
Image.new("RGB", (1080, 1920), (20, 40, 90)).save(b, "PNG")
with tempfile.TemporaryDirectory() as td:
    out = Path(td) / "r.mp4"
    sec = NR.render(b.getvalue(), w, out)
    check(out.exists() and out.stat().st_size > 10000, "영상 파일 생김")
    check(9.5 <= sec <= 12.5, f"길이 약 10~12초({sec}초 · 줄 수에 따라)")
cap = NR.caption(w, ["SLAVA FUNK!"])
check("출처: 인터풋볼" in cap and "🎵 추천 곡" in cap and cap.count("#") == 5, "게시글: 출처·추천 곡·해시태그")

print(f"\n실패: {len(fails)}")
sys.exit(1 if fails else 0)
