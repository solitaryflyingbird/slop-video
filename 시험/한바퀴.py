#!/usr/bin/env python3
"""작은 원고 하나로 비디오.py 를 끝까지 돌려 본다(목소리 없이). 임시 폴더에서만 만든다.

    python3 시험/한바퀴.py [--남기기 <폴더>]

교정지 화면 시험은 이어서 `node 시험/교정지.test.js <교정지/index.html>` (한바퀴가 puppeteer 가 있으면 알아서 부른다).
"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "도구"))
import 비디오 as V                                            # noqa: E402
from PIL import Image                                         # noqa: E402

ok = bad = 0


def check(name, cond, detail=""):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        print("  ✗", name, detail)


MD = """# 시험 원고

머리말은 건너뛴다.

---

[화면] 이 줄은 사람용 지시라 자막에 없다.

![표](표.png)

첫 비트예요. 표를 보여 줘요 (초안 — 정할 것).

두 번째 문장이에요! 세 번째 문장이죠?

+***+

![장면](그림/s01.png)

둘째 비트는 장면 그림이 화면을 꽉 채워요. 자막은 아래 띠 위에 얹어요. 아주 긴 문장이면 두 줄까지 나눠서 여러 장으로 보여 줘요, 띄어쓰기에서만 나눠요.

+***+

글만 있는 셋째 비트예요. 그림은 앞 비트 것을 이어 써요.
"""


def make(d):
    os.makedirs(os.path.join(d, "그림"))
    open(os.path.join(d, "원고.md"), "w", encoding="utf-8").write(MD)
    Image.new("RGB", (1200, 700), (40, 90, 70)).save(os.path.join(d, "표.png"))
    Image.new("RGB", (1536, 1024), (120, 60, 90)).save(os.path.join(d, "그림", "s01.png"))
    json.dump({"원고.md": {"01": {"title": "표 보기"}, "02": {"title": "장면"}}},
              open(os.path.join(d, "비트표.json"), "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=330:duration=20", "-ac", "2", os.path.join(d, "곡.mp3")], check=True)


def main():
    keep = sys.argv[sys.argv.index("--남기기") + 1] if "--남기기" in sys.argv else ""
    d = os.path.abspath(keep) if keep else tempfile.mkdtemp(prefix="슬롭비디오시험-")
    if keep:
        if os.path.exists(d) and os.listdir(d):
            raise SystemExit("빈 폴더를 주세요: " + d)
        os.makedirs(d, exist_ok=True)
    src = os.path.join(d, "원고")
    os.makedirs(src)
    make(src)

    # 1. 원고 나누기
    beats = V.parse(MD)
    check("비트 3개", len(beats) == 3, len(beats))
    said = " ".join(t for b in beats for k, t in b if k == "say")
    check("[화면] 은 빠짐", "사람용 지시" not in said)
    check("(초안 …) 괄호는 빠짐", "초안" not in said and "정할 것" not in said, said)
    check("그림 줄", beats[0][0] == ("img", "표.png") and beats[1][0] == ("img", "그림/s01.png"), beats[0][:1])
    check("문장 나누기", V.sentences("하나예요. 둘이에요! 셋?") == ["하나예요.", "둘이에요!", "셋?"])
    check("장면 그림 판정", V.is_scene("그림/s01.png") and not V.is_scene("표.png"))
    check("읽는 소리만 바뀜", V.reading("TRPG 와 AI") == "티알피지 와 에이아이")
    font = V.load_font()
    long = "아주 긴 문장이면 두 줄까지 나눠서 여러 장으로 보여 줘요, 띄어쓰기에서만 나눠요. " * 3
    cs = V.chunks(long.strip(), font, V.W - 160)
    check("자막 한 장은 두 줄까지", len(cs) > 1 and all(len(V.wrap(c, font, V.W - 160)) <= 2 for c in cs), len(cs))

    # 2. 끝까지 만들기
    out = os.path.join(d, "작품")
    r = subprocess.run([sys.executable, os.path.join(HERE, "도구", "비디오.py"), os.path.join(src, "원고.md"),
                        "--곡", os.path.join(src, "곡.mp3"), "--이름", "시험 영상", "--폴더", out],
                       capture_output=True, text=True)
    check("비디오.py 성공", r.returncode == 0, r.stderr[-800:])
    if r.returncode:
        return finish(d, keep)
    p = os.path.join(out, "시험 영상")
    data = json.load(open(os.path.join(p, "비트.json"), encoding="utf-8"))
    B = data["beats"]
    check("비트.json 비트 3개", len(B) == 3)
    check("비트표 제목", B[0]["title"] == "표 보기" and B[1]["title"] == "장면", [b["title"] for b in B])
    check("제목 없으면 첫 자막", B[2]["title"].startswith("글만 있는"), B[2]["title"])
    check("원고는 이름만(경로 안 남김)", data["원고"] == "원고.md" and data["곡"] == "곡.mp3", (data["원고"], data["곡"]))
    check("비트 시간이 이어짐", all(abs(B[i]["start"] + B[i]["dur"] - B[i + 1]["start"]) < 0.01 for i in range(2)))
    L = V.dur(os.path.join(p, "완성", "시험 영상.mp4"))
    check("완성 길이 = 비트 합", abs(L - data["len"]) < 0.2 and abs(L - sum(b["dur"] for b in B)) < 0.2, (L, data["len"]))
    srt = open(os.path.join(p, "완성", "시험 영상.srt"), encoding="utf-8").read()
    check("자막 srt", srt.count(" --> ") == sum(len(b["subs"]) for b in B) and "첫 비트예요." in srt)
    pf = os.path.join(p, "교정지")
    files = json.load(open(os.path.join(pf, "files.json"), encoding="utf-8"))
    check("교정지 파일 = 통째 영상 하나 + 포스터", sorted(files) == ["full.jpg", "full.mp4"] and data.get("full") == "full.mp4", files)
    check("교정지 파일이 다 있음", all(os.path.exists(os.path.join(pf, f)) for f in files))
    cd = V.dur(os.path.join(pf, "full.mp4"))
    check("교정지 영상 길이 = 통째", abs(cd - data["len"]) < 0.2, (cd, data["len"]))
    check("비트별 클립 없음", not any(re.fullmatch(r"b\d+\.mp4", f) for f in os.listdir(pf)), os.listdir(pf))
    page = open(os.path.join(pf, "index.html"), encoding="utf-8").read()
    check("페이지에 자료가 들어감", "__DATA__" not in page and "__TITLE__" not in page and "<title>시험 영상 영상 교정지</title>" in page)
    check("페이지에 내 컴퓨터 경로 없음", d not in page and os.path.expanduser("~") not in page)

    # 3. 다시 만들면 그림 틀을 다시 쓴다(판본 그대로)
    n0 = len(os.listdir(os.path.join(p, "작업", "틀")))
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "도구", "비디오.py"), os.path.join(src, "원고.md"),
                         "--곡", os.path.join(src, "곡.mp3"), "--이름", "시험 영상", "--폴더", out], capture_output=True, text=True)
    d2 = json.load(open(os.path.join(p, "비트.json"), encoding="utf-8"))
    check("다시 만들어도 판본 같음", r2.returncode == 0 and d2["stamp"] == data["stamp"], (data["stamp"], d2.get("stamp")))
    check("틀 늘지 않음", len(os.listdir(os.path.join(p, "작업", "틀"))) == n0)

    # 4. 잘못된 입력
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "도구", "비디오.py"), os.path.join(src, "원고.md"),
                         "--곡", "없는곡", "--폴더", out], capture_output=True, text=True)
    check("없는 곡은 알려 줌", r3.returncode != 0 and "곡이 없어요" in r3.stderr, r3.stderr[-200:])
    env = dict(os.environ); env.pop("TK", None)
    r4 = subprocess.run([sys.executable, os.path.join(HERE, "도구", "비디오.py"), os.path.join(src, "원고.md"),
                         "--곡", os.path.join(src, "곡.mp3"), "--목소리", "x", "--폴더", out], capture_output=True, text=True, env=env)
    check("목소리에 키 없으면 알려 줌", r4.returncode != 0 and "TK" in r4.stderr, r4.stderr[-200:])

    # 5. 교정지 화면
    js = os.path.join(HERE, "시험", "교정지.test.js")
    if shutil.which("node"):
        r5 = subprocess.run(["node", js, os.path.join(pf, "index.html")], capture_output=True, text=True)
        print(r5.stdout.strip())
        check("교정지 화면 시험", r5.returncode == 0, r5.stderr[-600:])
        # 그림 교정지: 같은 틀에 영상 없이 비트마다 처음 · 끝 그림(포스터를 그림으로 씀)
        pic = json.loads(json.dumps(data)); pic.pop("full", None)
        for b in pic["beats"]:
            b["frames"] = [{"src": "full.jpg", "label": "K" + b["id"][1:]}, {"src": "full.jpg", "label": "K" + b["id"][1:] + "b"}]
        tpl = open(os.path.join(HERE, "도구", "교정지틀.html"), encoding="utf-8").read()
        pp = os.path.join(pf, "그림.html")
        open(pp, "w", encoding="utf-8").write(tpl.replace("__DATA__", json.dumps(pic, ensure_ascii=False).replace("</", "<\\/")).replace("__TITLE__", "시험 그림"))
        r6 = subprocess.run(["node", os.path.join(HERE, "시험", "그림교정지.test.js"), pp], capture_output=True, text=True)
        print(r6.stdout.strip())
        check("그림 교정지 화면 시험", r6.returncode == 0, r6.stderr[-600:])
    # 6. 콘티: 그리는 순서 · 참조, 만들기, 화면(그림은 코덱스 없이 색칠한 것으로)
    cd = os.path.join(d, "콘티"); os.makedirs(os.path.join(cd, "그림"))
    cam = [[.5, .5, 1], [.5, .5, .7]]
    conti = {"name": "시험 콘티", "style": "S", "refs": {"인물": "인물.png"}, "막": [{"id": "1", "title": "첫 막", "prompt": "blue"}],
             "cuts": [{"id": "01", "막": "1", "title": "하나", "sec": 2, "cam": cam, "text": ["첫 문장."], "prompt": "P1", "refs": ["인물"]},
                      {"id": "02", "막": "1", "title": "둘", "sec": 9, "prompt": "P2",
                       "cuts": [{"id": "02a", "title": "둘 a", "sec": 1, "prompt": "P2a"}, {"id": "02b", "title": "둘 b", "sec": 1.5}]}]}
    cj = os.path.join(cd, "콘티.json"); json.dump(conti, open(cj, "w", encoding="utf-8"), ensure_ascii=False)
    for i, k in enumerate(["01", "02", "02a"]):
        Image.new("RGB", (1536, 1024), (60 + 60 * i, 90, 120)).save(os.path.join(cd, "그림", k + ".png"))
    import 콘티 as K
    big, small = K.lists(K.load(cj))
    check("콘티: 큰 컷 · 작은 컷 목록", [i["id"] for i in big["items"]] == ["01", "02"] and [i["id"] for i in small["items"]] == ["02a"])
    check("콘티: 작은 컷은 큰 컷 그림을 첫 참조로", small["items"][0]["refs"][0] == "컷 02" and small["refs"]["컷 02"] == "그림/02.png")
    C2 = K.load(cj)
    check("콘티: 영역 01-02 → 그릴 작은 컷", K.region(C2, "01-02") == ["02a"] and K.region(C2, "02") is None and K.region(C2, "02a") is None)
    check("콘티: 막의 색이 붙음", all("blue" in i["prompt"] for i in big["items"] + small["items"]))
    r7 = subprocess.run([sys.executable, os.path.join(HERE, "도구", "콘티.py"), "만들기", cj], capture_output=True, text=True)
    check("콘티: 만들기 — 나뉜 컷은 작은 컷 길이로", r7.returncode == 0 and "재생 컷 3 · 4.5초" in r7.stdout, r7.stdout + r7.stderr[-300:])
    conti["cuts"][1]["id"] = "01"; json.dump(conti, open(os.path.join(cd, "겹침.json"), "w", encoding="utf-8"), ensure_ascii=False)
    r8 = subprocess.run([sys.executable, os.path.join(HERE, "도구", "콘티.py"), "만들기", os.path.join(cd, "겹침.json")], capture_output=True, text=True)
    check("콘티: 겹친 id 는 알려 줌", r8.returncode != 0 and "겹쳐요" in r8.stderr)
    if shutil.which("node"):
        r9 = subprocess.run(["node", os.path.join(HERE, "시험", "콘티.test.js"), os.path.join(cd, "교정지", "index.html")], capture_output=True, text=True)
        print(r9.stdout.strip())
        check("콘티 화면 시험", r9.returncode == 0, r9.stderr[-600:])
    return finish(d, keep)


def finish(d, keep):
    print("%d 통과 · %d 실패%s" % (ok, bad, ("   (남김 " + d + ")") if keep else ""))
    if not keep:
        shutil.rmtree(d, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
