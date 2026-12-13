"""최고의 순간 클립 릴스(2026-12-13) — 네트워크 없음.  python tests/test_clip_reel.py"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from tpl import clip_reel as CR, inbox as IB  # noqa: E402

fails = []


def check(cond, msg):
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


# 1) 영상 메시지 알아보기
check(CR.is_clip({"video": {"file_id": "V1"}}) == "V1", "영상 메시지")
check(CR.is_clip({"document": {"file_id": "D1", "mime_type": "video/quicktime"}}) == "D1", "영상 파일(문서로 보냄)")
check(CR.is_clip({"photo": [{"file_id": "P"}]}) == "", "사진은 영상 아님")
check(CR.is_clip({"text": "제3장 12만"}) == "", "글은 영상 아님")

# 2) 받기: 대기 줄에 넣고 답장 · 20MB 넘으면 안내만
st, said = {}, []
check(IB.take({"message_id": 9, "video": {"file_id": "V1", "file_size": 5_000_000}}, st, said.append) is True, "영상 받으면 처리함")
check(st["clips"][0]["status"] == "new" and st["clips"][0]["file_id"] == "V1", "편집 대기 줄에 들어감")
check("5~10분" in said[-1], "받았다고 답장")
st2, said2 = {}, []
IB.take({"message_id": 10, "video": {"file_id": "V2", "file_size": 30_000_000}}, st2, said2.append)
check(not st2.get("clips") and "20MB" in said2[-1], "20MB 넘으면 대기 줄에 안 넣고 안내")

# 3) 글 정하기: 영상만 → 오늘 추천 사용 · 글 같이 → 그 글 · 둘 다 없음 → 기본
pick = {"date": "2026-12-13", "title": "박지성 아스날전 헤더 결승골", "series": "일 슈퍼세이브·전설의 순간", "hook": "16년 전 오늘",
        "key": "결승골", "player": "박지성", "caption": "16년 전 오늘 박지성의 헤더.", "hashtags": ["#박지성", "#맨유", "#해외축구"]}
p = CR.plan("", pick)
check(p["title"] == "박지성 아스날전 헤더 결승골" and p["hook"] == "16년 전 오늘", "영상만 → 오늘 추천으로 제목·훅")
check("·" not in p["series"], "폰트에 없는 '·' 는 바꿈")
check(len(p["tags"]) == 5 and p["post"].endswith(" ".join(p["tags"])), "해시태그 정확히 5개")
check(CR.plan("손흥민 노리치전 멀티골", pick)["title"] == "손흥민 노리치전 멀티골", "글을 같이 보내면 그 글이 제목")
check(CR.plan("", {})["title"] == "최고의 순간", "추천도 글도 없으면 기본 제목")
check(CR.today_pick("2026-12-14", fetch=lambda: json.dumps(pick)) == {}, "날짜가 다른 추천은 안 씀")
check(CR.today_pick("2026-12-13", fetch=lambda: json.dumps(pick))["player"] == "박지성", "오늘 추천 읽기")
check(CR.five_tags(["#a", "a", "#b c"]) == ["#a", "#bc", "#해외축구", "#축구", "#최고의순간"], "태그 중복·띄어쓰기 정리")

# 4) 편집: 가로 영상 → 1080x1920 · 소리 유지
ff = CR._ffmpeg()
if shutil.which(ff) or Path(ff).exists():
    with tempfile.TemporaryDirectory() as td:
        src, out = Path(td) / "s.mp4", Path(td) / "o.mp4"
        subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=2", "-f", "lavfi",
                        "-i", "sine=duration=2", "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(src)], check=True)
        CR.render(src, p, out)
        probe = subprocess.run([ff, "-i", str(out)], capture_output=True, text=True).stderr
        check("1080x1920" in probe, "세로 1080x1920")
        check("Audio:" in probe, "원본 소리 유지")
        check(not (Path(td) / "o.tmp.mp4").exists(), "임시 파일 정리")
else:
    print("  (ffmpeg 없음 — 편집 시험 건너뜀)")

print("\n실패", len(fails))
sys.exit(1 if fails else 0)
