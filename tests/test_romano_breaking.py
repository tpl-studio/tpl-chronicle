"""로마노 HWG 속보 후보(2026-12-06 대표님 '로마노는 가장 중요') — 네트워크·API 없음."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from tpl import chronicle_auto as A, feeds as FD  # noqa: E402

fails = []


def check(cond, msg):
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


said = []
A.say = lambda t, preview=True, buttons=None, silent=False: said.append((t, buttons)) or True
st = {}
A.load_state = lambda: (None, st)
A.save_state = lambda d, s_, msg="": None
A.collect = lambda c, errs, log=print: [{"title": "x"}]
posts = [{"id": "111", "url": "https://x.com/FabrizioRomano/status/111", "text": "🚨 Player to Club, here we go!", "at": "2026-12-07T09:01",
          "article": "https://example.com/hwg"}]
FD.romano_posts = lambda items, seen, limit=6, log=print: [p for p in posts if p["id"] not in seen]
r = A.run_romano(lambda m: None)
check(len(said) == 1 and "로마노 HERE WE GO" in said[0][0] and said[0][1][0][0][1] == "chr:mk:r111", "HWG → 속보 후보 + 만들기 버튼")
check("111" in st["hwg_seen"] and st["offers"]["r111"]["url"] == "https://example.com/hwg", "본 게시물 기록 · 버튼은 기사 주소로 제작")
A.run_romano(lambda m: None)
check(len(said) == 1, "같은 게시물은 다시 안 보냄")
check(A.button_tap(st, "chr:mk:r111").startswith("👍"), "버튼 누르면 제작 줄에 들어감")
print(f"\n실패: {len(fails)}")
sys.exit(1 if fails else 0)
