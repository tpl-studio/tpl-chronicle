"""댕무비 릴스(2026-12-14) — 네트워크 없음.  python tests/test_dang_reel.py"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from tpl import clip_reel as CR, dang_reel as DR, inbox as IB  # noqa: E402

fails = []


def check(cond, msg):
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


# 1) 알아보기: 설명 '댕' 영상만 댕무비 · 그냥 영상은 최고의 순간 그대로
check(DR.is_dang({"caption": "댕", "video": {"file_id": "V1"}}) == "V1", "설명 '댕' 영상")
check(DR.is_dang({"caption": "댕무비 타짜", "video": {"file_id": "V2"}}) == "V2", "설명 '댕무비 타짜'")
check(DR.is_dang({"video": {"file_id": "V3"}}) == "", "설명 없는 영상은 댕무비 아님")
check(DR.is_dang({"caption": "댕댕이 귀엽다", "video": {"file_id": "V4"}}) == "", "'댕댕이'는 댕무비 아님")
check(DR.is_go("댕 완성") and DR.is_go("댕무비 만들어") and not DR.is_go("댕"), "'댕 완성' 알아보기")

# 2) 받기
st, said = {}, []
IB.take({"message_id": 1, "caption": "댕", "video": {"file_id": "A", "file_size": 3_000_000}}, st, said.append)
IB.take({"message_id": 2, "caption": "댕", "video": {"file_id": "B", "file_size": 3_000_000}}, st, said.append)
check([x["file_id"] for x in st["dang"]] == ["A", "B"] and not st.get("clips"), "댕무비 줄에 순서대로 · 최고의 순간 줄엔 안 들어감")
check("2번째" in said[-1] and "댕 완성" in said[-1], "몇 번째 받았는지 답장")
IB.take({"message_id": 3, "text": "댕 완성"}, st, said.append)
check(st.get("dang_go") is True, "'댕 완성' → 바로 만들기")
st2, s2 = {}, []
IB.take({"message_id": 4, "video": {"file_id": "C", "file_size": 3_000_000}}, st2, s2.append)
check(st2.get("clips") and not st2.get("dang"), "설명 없는 영상은 예전처럼 최고의 순간")

# 3) 언제 만드나
q = {"dang": [{"status": "new", "at": "2026-12-16T19:00:00"}]}
check(not DR.ready(q, "2026-12-16T19:05:00"), "5분 뒤엔 아직 기다림")
check(DR.ready(q, "2026-12-16T19:08:30"), "8분 지나면 만듦")
check(DR.ready(dict(q, dang_go=True), "2026-12-16T19:01:00"), "'댕 완성'이면 바로")
check(not DR.ready({"dang": [{"status": "done", "at": "2026-12-16T19:00:00"}]}, "2026-12-16T20:00:00"), "다 만든 건 다시 안 만듦")

# 4) 글
pick = {"date": "2026-12-16", "movie": "타짜", "title": "댕무비 <타짜>", "hook": "묻고 더블로 가", "hook_yellow": "더블",
        "lines": ["묻고 더블로 가", "이 ×끼가"], "caption": "묻고 더블로 가 🐶\n이 장면 아는 사람?",
        "hashtags": ["#댕무비", "#타짜패러디", "#강아지릴스", "#설이네", "#웃긴영상", "#여섯번째"]}
check(DR.today_dang("2026-12-17", fetch=lambda: json.dumps(pick))["movie"] == "타짜", "다음 날 만들어도 그 장면 씀")
check(DR.today_dang("2026-12-21", fetch=lambda: json.dumps(pick)) == {}, "4일 넘은 장면은 안 씀")
p = DR.plan("댕", pick)
check(p["title"] == "댕무비 <타짜>" and p["yellow"] == "더블", "제목·노란 단어")
check(len(p["tags"]) == 5 and p["post"].endswith(" ".join(p["tags"])), "해시태그 정확히 5개")
check("@ssehxn__" in p["post"], "게시글에 본계정")
check(DR.plan("댕 신세계", pick)["title"] == "댕무비 <신세계>" and DR.plan("댕 신세계", pick)["lines"] == [], "다른 영화 이름을 적으면 그 이름 · 추천 대사는 안 씀")
check(DR.mask("야이 참새 좆만한 새끼야") == "야이 참새 ㅈ만한 ×끼야", "욕설 가리기")

# 5) 자막 시각
segs = [(0.3, 1.8, "묻고 더블로"), (2.2, 3.6, "이 새끼가")]
check(DR.timeline(["묻고 더블로 가", "이 ×끼가"], segs, 10)[0][:2] == (0.3, 2.2), "인식 줄 수 = 대사 줄 수 → 그 시각(짧은 빈틈은 이어 줌)")
tl = DR.timeline(["가나다라", "마바사아", "자차카타"], segs, 10)
check(len(tl) == 3 and tl[0][0] == 0.3 and tl[-1][1] <= 10, "줄 수가 다르면 말하는 구간에 글자 수만큼 나눔")
check(DR.timeline([], segs, 10)[1][2] == "이 ×끼가", "대사가 없으면 인식 글(욕설 가림)")
check(len(DR.timeline(["가", "나"], [], 6)) == 2, "인식 실패해도 고르게 나눔")
check(all(b <= 4 for _, b, _ in DR.timeline(["가", "나"], [(0, 9, "x")], 4)), "끝 화면 전에는 자막 끝")

# 6) 실제로 만들어 보기(ffmpeg 있을 때만)
ff = CR._ffmpeg()
if shutil.which(ff) or Path(ff).exists():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        clips = []
        for i, (sz, au) in enumerate([("720x1280", True), ("1280x720", False)]):
            c = td / f"c{i}.mp4"
            cmd = [ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={sz}:rate=30:duration=3"]
            if au:
                cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-shortest"]
            subprocess.run(cmd + ["-pix_fmt", "yuv420p", str(c)], check=True)
            clips.append(c)
        out = td / "dang.mp4"
        tot = DR.render(clips, DR.plan("댕", pick), out, segs=[])
        w, h, dur, has_a = CR.probe(out)
        check((w, h) == (1080, 1920) and abs(dur - 6) < 0.3 and has_a, f"세로 릴스 1080x1920 · 두 영상 이어 6초 · 소리 있음({w}x{h} {dur:.1f}s)")
else:
    print("  건너뜀: ffmpeg 없음")

print(f"\n실패 {len(fails)}")
sys.exit(1 if fails else 0)
