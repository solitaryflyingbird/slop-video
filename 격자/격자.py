#!/usr/bin/env python3
"""격자 — 비트마다 여러 안을 나란히 두고 고르는 페이지(폰용). 콘티메이커와 따로 관리하고, 콘티.json 만 같이 쓴다.
    python3 격자/격자.py "<작품>/콘티.json"      → <작품>/격자/(index.html · files.json · 그림 · 영상)
격자 — 큰 컷 = 자리, 자리마다 안이 여럿. 첫 안은 언제나 콘티 그대로이고, 나머지는 큰 컷의 `안` 에 적는다:
  "안": [{"id": "15-2", "title": "…", "note": "한 줄 이유", 그리고 셋 중 하나
          "영상": "<mp4>", "구간": [처음초, 끝초](선택)  |  "그림": "<png>", "sec": 3, "cam": …  |  "큰컷": true(나누지 않은 큰 컷 한 장)}]
  id 는 "<큰 컷 id>-<번호>"(첫 안이 -1 이라 2부터). 번호는 다시 쓰지 않는다 — 고른 길과 이음 표시가 id 로 남는다.
"""
import hashlib, json, os, subprocess, sys, time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "도구"))
from 콘티 import load  # 콘티.json 을 읽고 살피는 일은 콘티메이커가 맡는다


def build(path):
    C, base = load(path), os.path.dirname(os.path.abspath(path))
    out = os.path.join(base, "격자"); os.makedirs(out, exist_ok=True)
    files, seen = [], set()

    def fresh(name, src):
        files.append(name) if name not in files else None
        d = os.path.join(out, name)
        return not os.path.exists(d) or os.path.getmtime(d) < max(os.path.getmtime(src), os.path.getmtime(path) if name.endswith(".mp4") else 0)

    def pic(src, name):
        if not os.path.exists(src):
            raise SystemExit("그림이 없어요: " + src)
        if fresh(name, src):
            im = Image.open(src).convert("RGB"); im.thumbnail((1100, 1100)); im.save(os.path.join(out, name), "JPEG", quality=80)
        w, h = Image.open(os.path.join(out, name)).size
        return {"k": "i", "src": name, "r": round(h / w, 4)}

    def still(c, img, name):
        return dict(pic(img, name), sec=c["sec"], cam=c.get("cam") or [[.5, .5, 1], [.5, .5, 1]], text=c.get("text", []))

    def own(c):                                        # 콘티 그대로
        g = lambda i: os.path.join(base, "그림", i + ".png")
        return [still(s, g(s["id"] if s.get("prompt") else c["id"]), (s["id"] if s.get("prompt") else c["id"]) + ".jpg") for s in (c.get("cuts") or [c])]

    def alt(c, a):
        if a.get("영상"):
            src, name = os.path.join(base, a["영상"]), a["id"] + ".mp4"
            if not os.path.exists(src):
                raise SystemExit("영상이 없어요: " + src)
            s, e = a.get("구간") or (0, None)
            if fresh(name, src):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s)] + (["-t", str(e - s)] if e else []) + ["-i", src, "-an", "-vf", "scale=960:540:force_original_aspect_ratio=increase,crop=960:540,setsar=1",
                                "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-tune", "animation", "-g", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(out, name)], check=True)
            sec = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(out, name)]).decode())
            return [{"k": "v", "src": name, "sec": round(sec, 2), "text": a.get("text", c.get("text") or [t for s in c.get("cuts", []) for t in s.get("text", [])])}]
        if a.get("큰컷"):
            return [still(c, os.path.join(base, "그림", c["id"] + ".png"), c["id"] + ".jpg")]
        if a.get("그림"):
            return [still(dict({"sec": c["sec"], "text": c.get("text", [])}, **a), os.path.join(base, a["그림"]), a["id"] + ".jpg")]
        raise SystemExit(a["id"] + ": 영상 · 그림 · 큰컷 가운데 하나가 있어야 해요")

    def thumb(vid, clips):
        name, c = vid + "_t.jpg", max(clips, key=lambda k: k["sec"])
        src = os.path.join(out, c["src"])
        if fresh(name, src):
            if c["k"] == "v":
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % (c["sec"] * .9), "-i", src, "-frames:v", "1", "-vf", "scale=256:-2", "-q:v", "5", os.path.join(out, name)], check=True)
            else:
                im = Image.open(src); w, h = im.size; t = (h - w * 9 // 16) // 2; im.crop((0, t, w, t + w * 9 // 16)).resize((256, 144)).save(os.path.join(out, name), "JPEG", quality=78)
        return name

    spots = []
    for c in C["cuts"]:
        vs = [{"id": c["id"] + "-1", "title": "콘티", "note": "", "clips": own(c)}]
        vs += [{"id": a["id"], "title": a["title"], "note": a.get("note", ""), "clips": alt(c, a)} for a in c.get("안", [])]
        for v in vs:
            if v["id"] in seen or not v["id"].startswith(c["id"] + "-"):
                raise SystemExit("안 id 가 겹치거나 자리와 안 맞아요: " + v["id"])
            seen.add(v["id"]); v["t"] = thumb(v["id"], v["clips"])
        spots.append({"id": c["id"], "title": c["title"], "안": vs})
    data = {"name": C["name"], "자리": spots, "made": time.strftime("%Y-%m-%d %H:%M")}
    data["stamp"] = hashlib.sha1(json.dumps(spots, ensure_ascii=False).encode()).hexdigest()[:6]
    page = open(os.path.join(HERE, "격자틀.html"), encoding="utf-8").read()
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")).replace("__TITLE__", C["name"]))
    json.dump(files, open(os.path.join(out, "files.json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = 1
    for s in spots: n *= len(s["안"])
    print("자리 %d · 안 %d · 길 %d가지 · 파일 %d개 %.1fMB" % (len(spots), len(seen), n, len(files), sum(os.path.getsize(os.path.join(out, f)) for f in files) / 1e6))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    build(sys.argv[1])
