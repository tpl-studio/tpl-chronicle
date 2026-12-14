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
pick = {"date": "2026-12-13", "player": "박지성", "name": "박지성", "match": "맨체스터 유나이티드 vs 아스날", "chip": "EPL 헤더 결승골",
        "date_text": "2010.12.13", "caption": "16년 전 오늘 박지성의 헤더.", "hashtags": ["#박지성", "#맨유", "#해외축구"]}
p = CR.plan("", pick, 6)
check(p["name"] == "박지성" and p["match"].startswith("맨체스터") and p["chip"] == "EPL 헤더 결승골", "영상만 → 오늘 추천으로 이름·대진·칩")
check(p["date"] == "2010.12.13" and p["post"].startswith("최고의 순간 · 박지성") and "#6" not in p["post"], "날짜 · 번호 없음")
check(len(p["tags"]) == 5 and p["post"].endswith(" ".join(p["tags"])), "해시태그 정확히 5개")
check(CR.plan("손흥민 노리치전", pick, 6)["name"] == "손흥민 노리치전" and CR.plan("손흥민 노리치전", pick, 6)["match"] == "", "다른 장면 글을 보내면 그 글 · 추천 정보는 안 씀")
check(CR.plan("박지성 헤더", pick, 6)["match"].startswith("맨체스터"), "추천 선수 이름이 글에 있으면 추천 정보 같이 씀")
check(CR.plan("", {}, 3)["name"] == "해외축구", "추천도 글도 없으면 기본")
check(CR.today_pick("2026-12-14", fetch=lambda: json.dumps(pick)) == {}, "날짜가 다른 추천은 안 씀")
check(CR.today_pick("2026-12-13", fetch=lambda: json.dumps(pick))["player"] == "박지성", "오늘 추천 읽기")
check(CR.five_tags(["#a", "a", "#b c"]) == ["#a", "#bc", "#해외축구", "#축구", "#최고의순간"], "태그 중복·띄어쓰기 정리")
st3, said3 = {}, []
IB.take({"message_id": 11, "text": "최고의 순간 7번부터"}, st3, said3.append)
check(st3.get("moment_next") == 7 and "#7" in said3[-1], "번호 맞추기")

# 3-2) 15초 구성(2026-12-13 대표님 "15초 기준")
for d in (2, 3, 5, 8, 12, 20, 40):
    sg = CR.segments(d)
    tot = sum((b - a) / c for a, b, c, _, _ in sg)
    check(abs(tot - 15) < 0.05, f"{d}초 녹화 → 15초")
    check(all(0 <= a < b <= d for a, b, _, _, _ in sg), f"{d}초 녹화 구간이 원본 안")
check(CR.segments(20)[0][1] == 20 and CR.segments(20)[-1][4], "긴 녹화는 끝(골 장면)을 남기고 마지막에 다시 보기")

# 3-3) 화면 녹화에서 영상 자리만(유튜브 댓글·버튼 빼기)
import numpy as _np  # noqa: E402
with tempfile.TemporaryDirectory() as td:
    ff0 = CR._ffmpeg()
    rec = Path(td) / "rec.mp4"            # 세로 화면 녹화 흉내: 위 영상(움직임) + 아래 회색 글자판(정지)
    subprocess.run([ff0, "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=720x406:rate=30:duration=3",
                    "-f", "lavfi", "-i", "color=c=gray:size=720x874:rate=30:duration=3",
                    "-filter_complex", "[1:v]drawbox=x=40:y=80:w=300:h=60:color=white:t=fill[g];[0:v][g]vstack", "-c:v", "libx264",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", str(rec)], check=True)
    vw, vh, d, _ = CR.probe(rec)
    b = CR.video_box(rec, vw, vh, d)
    check(b is not None and b[1] + b[3] <= 420 and b[3] > 250, f"세로 화면 녹화 → 아래 글자판 빼고 영상 자리만 {b}")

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
        check(14.5 < CR.probe(out)[2] < 15.5, "2초 녹화도 다시 보기로 15초")
        check("Audio:" in probe, "원본 소리 유지")
        check(not (Path(td) / "o.tmp.mp4").exists(), "임시 파일 정리")
        out2 = Path(td) / "o2.mp4"
        CR.render(src, p, out2, "stands")
        check(out2.exists() and "1080x1920" in subprocess.run([ff, "-i", str(out2)], capture_output=True, text=True).stderr, "관중석 의자판도 만들어짐")
        check(sorted(x.name for x in Path(td).iterdir()) == ["o.mp4", "o2.mp4", "s.mp4"], "그림 판 임시 파일 남지 않음")
else:
    print("  (ffmpeg 없음 — 편집 시험 건너뜀)")

print("\n실패", len(fails))
sys.exit(1 if fails else 0)
