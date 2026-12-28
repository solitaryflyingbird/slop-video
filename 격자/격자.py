#!/usr/bin/env python3
"""격자 — 비트마다 여러 안을 나란히 두고 고르는 페이지(폰용). 정본은 콘티.json 하나.
    python3 격자/격자.py "<작품>/콘티.json"      → <작품>/격자/(index.html · files.json · 그림 · 영상)
격자 — 큰 컷 = 자리, 자리마다 안이 여럿. 첫 안은 언제나 콘티 그대로이고, 나머지는 큰 컷의 `안` 에 적는다:
  "안": [{"id": "15-2", "title": "…", "note": "한 줄 이유", 그리고 넷 중 하나
          "영상": "<mp4>", "구간": [처음초, 끝초](선택)  |  "그림": "<png>", "sec": 3, "cam": …  |  "그림들": [{"그림": …, "sec": 1, "cam": …}, …]  |  "큰컷": true(나누지 않은 큰 컷 한 장)}]
  자막은 영상에 박지 않는다. `text` 에 적으면 화면 아래에 뜬다: ["글", …](길이를 똑같이 나눔) 또는 [["글", 처음초, 끝초], …](그 시각에만)
  새것: 콘티 맨 위의 "새것": ["204-3", …] = 마지막 말로 새로 만든 안. 화면에 하늘색으로 뜬다(확정한 칸에서도 옆에 보인다). 다음 말로 새로 만들면 통째로 바꾼다
  넘김: 큰 컷에 "넘김": 70 = 그 칸의 70% 부터 다음 칸이 겹치며 짙어져 100% 에서 완전히 바뀐다. 화면에서 바꾼 것은 db `xf/<자리>`(v, -1 = 끔)에 남고 그것이 이긴다
  화이름: 한 화를 나눠 작업할 때 "화" 를 1 · 1.5 처럼 적고 콘티 맨 위에 "화이름": {"1": "1화 앞", "1.5": "1화 뒤"}. 번호는 묶음을 넘어 이어진다
  화: 큰 컷에 "화": 2 를 적으면 2화 탭에 나온다(없으면 1). 사람이 화면에서 옮긴 것은 db `ep/<자리>` 에 남고 그것이 이긴다
  컷 줄: 큰 컷에 `컷들` 을 적고 안에 {"id": "01e-5", "title": "컷 줄", "컷줄": true} 를 두면, 그 안은 컷을 차례로 트는 것(굽지 않는다)이 된다
  "컷들": [{"id": "flag", "title": "깃발", "sec": 3(그림일 때 길이), "text": ["자막", …](컷 길이에 맞춰 나뉜다), "쓸것": "v1",
            "그림재료": [{"id": "g1", "title": "…", "그림": "<png>", "cam": …}], "영상재료": [{"id": "v1", "title": "…", "영상": "<mp4>", "from": "g1"}]}]
  재료 id 는 큰 컷 안에서 하나뿐이고(g = 그림, v = 영상) 다시 쓰지 않는다. 사람이 고른 재료 · 킵 · 빼기 · 길이 · 순서는 db `cuts/<안 id>` 에 남는다
  id 는 "<큰 컷 id>-<번호>"(첫 안이 -1 이라 2부터). 번호는 다시 쓰지 않는다 — 고른 길과 이음 표시가 id 로 남는다.
"""
import hashlib, json, os, subprocess, sys, time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from 콘티 import load


def build(path):
    C, base = load(path), os.path.dirname(os.path.abspath(path))
    out = os.path.join(base, "격자"); os.makedirs(out, exist_ok=True)
    files, seen, same = [], set(), {}

    def fresh(name, src):
        files.append(name) if name not in files else None
        d = os.path.join(out, name)
        return not os.path.exists(d) or os.path.getmtime(d) < max(os.path.getmtime(src), os.path.getmtime(path) if name.endswith(".mp4") else 0)

    def pic(src, name):
        if not os.path.exists(src):
            raise SystemExit("그림이 없어요: " + src)
        name = same.setdefault(hashlib.sha1(open(src, "rb").read()).hexdigest(), name)      # 같은 그림은 한 번만 굽는다(판 하나 511개까지)
        if fresh(name, src):
            im = Image.open(src).convert("RGB"); im.thumbnail((1100, 1100)); im.save(os.path.join(out, name), "JPEG", quality=80)
        w, h = Image.open(os.path.join(out, name)).size
        return {"k": "i", "src": name, "r": round(h / w, 4)}

    def still(c, img, name):
        return dict(pic(img, name), sec=c["sec"], cam=c.get("cam") or [[.5, .5, 1], [.5, .5, 1]], text=c.get("text", []))

    def own(c):                                        # 콘티 그대로
        g = lambda i: os.path.join(base, "그림", i + ".png")
        return [still(s, g(s["id"] if s.get("prompt") else c["id"]), (s["id"] if s.get("prompt") else c["id"]) + ".jpg") for s in (c.get("cuts") or [c])]

    def video(src, name, cut=None):                    # 폰용으로 줄여 굽고 길이(초)를 돌려준다
        if not os.path.exists(src):
            raise SystemExit("영상이 없어요: " + src)
        s, e = cut or (0, None)
        if fresh(name, src):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s)] + (["-t", str(e - s)] if e else []) + ["-i", src, "-an", "-vf", "scale=960:540:force_original_aspect_ratio=increase,crop=960:540,setsar=1",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-tune", "animation", "-g", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(out, name)], check=True)
        return round(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(out, name)]).decode()), 2)

    def cuts(c):                                       # 컷 줄: 컷마다 그림재료 · 영상재료를 따로
        ids, res = set(), []
        for k in c["컷들"]:
            ms = []
            for m in k.get("그림재료", []) + k.get("영상재료", []):
                if m["id"] in ids or m["id"][0] != ("v" if m.get("영상") else "g"):
                    raise SystemExit("재료 id 가 겹치거나 g · v 가 아니에요: " + m["id"])
                ids.add(m["id"]); f = c["id"] + "_" + m["id"]
                if m.get("영상"):
                    x = {"k": "v", "src": f + ".mp4", "sec": video(os.path.join(base, m["영상"]), f + ".mp4")}
                else:
                    x = dict(pic(os.path.join(base, m["그림"]), f + ".jpg"), cam=m.get("cam") or [[.5, .5, 1], [.5, .5, .94]])
                ms.append(dict(x, id=m["id"], title=m.get("title", k["title"]), t=thumb(f, [dict(x, sec=x.get("sec", 1))], .3), **({"from": m["from"]} if m.get("from") else {})))
            if not ms or (k.get("쓸것") and k["쓸것"] not in [m["id"] for m in ms]):
                raise SystemExit("컷에 쓸 재료가 없어요: " + k["id"])
            res.append({"id": k["id"], "title": k["title"], "sec": k.get("sec", 3), "text": k.get("text", []), "def": k.get("쓸것") or ms[0]["id"], "mats": ms})
        return res

    def alt(c, a):
        if a.get("영상"):
            src, name = os.path.join(base, a["영상"]), a["id"] + ".mp4"
            sec = video(src, name, a.get("구간"))
            return [{"k": "v", "src": name, "sec": sec, "text": a.get("text", c.get("text") or [t for s in c.get("cuts", []) for t in s.get("text", [])])}]
        if a.get("큰컷"):
            return [still(c, os.path.join(base, "그림", c["id"] + ".png"), c["id"] + ".jpg")]
        if a.get("그림"):
            return [still(dict({"sec": c["sec"], "text": c.get("text", [])}, **a), os.path.join(base, a["그림"]), a["id"] + ".jpg")]
        if a.get("그림들"):                              # 여러 장을 이어서 한 안으로
            return [still(dict({"sec": c["sec"]}, **g), os.path.join(base, g["그림"]), a["id"] + chr(97 + i) + ".jpg") for i, g in enumerate(a["그림들"])]
        raise SystemExit(a["id"] + ": 영상 · 그림 · 그림들 · 큰컷 가운데 하나가 있어야 해요")

    def thumb(vid, clips, at=.9):
        name, c = vid + "_t.jpg", max(clips, key=lambda k: k["sec"])
        src = os.path.join(out, c["src"])
        if fresh(name, src):
            if c["k"] == "v":
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % (c["sec"] * at), "-i", src, "-frames:v", "1", "-vf", "scale=256:-2", "-q:v", "5", os.path.join(out, name)], check=True)
            else:
                im = Image.open(src); w, h = im.size; t = (h - w * 9 // 16) // 2; im.crop((0, t, w, t + w * 9 // 16)).resize((256, 144)).save(os.path.join(out, name), "JPEG", quality=78)
        return name

    new = set(C.get("새것", []))
    spots = []
    for c in C["cuts"]:
        vs = [{"id": c["id"] + "-1", "title": "콘티", "note": "", "clips": own(c)}]
        vs += [dict({"id": a["id"], "title": a["title"], "note": a.get("note", "")}, **({"n": 1} if a["id"] in new else {}), **({"cuts": cuts(c)} if a.get("컷줄") else {"clips": alt(c, a)})) for a in c.get("안", [])]
        for v in vs:
            if v["id"] in seen or not v["id"].startswith(c["id"] + "-"):
                raise SystemExit("안 id 가 겹치거나 자리와 안 맞아요: " + v["id"])
            seen.add(v["id"]); v["t"] = v["cuts"][0]["mats"][0]["t"] if v.get("cuts") else thumb(v["id"], v["clips"])
        spots.append(dict({"id": c["id"], "title": c["title"], "안": vs}, **({"화": c["화"]} if c.get("화", 1) != 1 else {}), **({"넘김": c["넘김"]} if c.get("넘김") else {})))
    if new - seen:
        raise SystemExit("「새것」에 없는 안이 있어요: " + ", ".join(sorted(new - seen)))
    data = {"name": C["name"], "자리": spots, "made": time.strftime("%Y-%m-%d %H:%M")}
    if C.get("화이름"): data["화이름"] = C["화이름"]
    data["stamp"] = hashlib.sha1(json.dumps(spots, ensure_ascii=False).encode()).hexdigest()[:6]
    page = open(os.path.join(HERE, "격자틀.html"), encoding="utf-8").read()
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")).replace("__TITLE__", C["name"]))
    json.dump(files, open(os.path.join(out, "files.json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = 1
    for s in spots: n *= len(s["안"])
    print("자리 %d · 안 %d · 길 %d가지 · 파일 %d개 %.1fMB" % (len(spots), len(seen), n, len(files), sum(os.path.getsize(os.path.join(out, f)) for f in files) / 1e6))


def numbers(path):
    """화면에 보이는 번호 → 안쪽 id · 제목(차례대로 매긴다)"""
    n = {}
    for c in sorted(load(path)["cuts"], key=lambda c: c.get("화", 1)):
        e = int(c.get("화", 1)); n[e] = n.get(e, 0) + 1
        print("%d\t%s\t%s" % (e * 100 + n[e], c["id"], c["title"]))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--번호":
        sys.exit(numbers(sys.argv[2]))
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    build(sys.argv[1])
