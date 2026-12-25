#!/usr/bin/env python3
"""콘티메이커 — 콘티.json 하나로 큰 컷(대콘티)과 그 아래 작은 컷을 그리고, 한눈에 보고 틀어 보는 페이지를 만든다.

    python3 도구/콘티.py 그리기 "<작품>/콘티.json" [컷 ...] [--다시] [--동시 4]
    python3 도구/콘티.py 그리기 "<작품>/콘티.json" 05-06          영역 — 05부터 06까지의 작은 컷 전부를 한 번에(최대 8장씩)
    python3 도구/콘티.py 만들기 "<작품>/콘티.json"

콘티.json (정본 — 순서 · 길이 · 카메라 · 문장 · 그림 설명은 전부 여기서만 고친다. 경로는 이 파일 기준)
  {"name": "…", "원고": "…",
   "style": "<모든 그림에 붙는 영문 규칙>", "refs": {"소년": "<참조 그림 경로>", …},
   "막":   [{"id": "1", "title": "…", "prompt": "<그 막의 색 · 빛, 영문>"}, …],
   "cuts": [{"id": "01", "막": "1", "title": "…", "sec": 4, "cam": [[.5,.5,1],[.5,.45,.7]],
             "text": ["원고 문장", …], "prompt": "<영문 장면>", "refs": ["소년"],
             "cuts": [ {작은 컷 — 같은 모양, id 는 "01a" …}, … ]}, …]}
  - cam = [처음, 끝], 하나는 [중심x, 중심y, 폭] (0~1, 그림 기준). 없으면 가만히.
  - 작은 컷이 있으면 재생에서는 큰 컷 대신 작은 컷들이 나온다. 큰 컷 그림은 작은 컷들의 첫째 참조가 된다.
  - refs 에 "컷 05" 라고 쓰면 그 큰 컷의 그림을 참조한다(영역 안의 앞뒤 컷을 이을 때).
  - prompt 가 없는 작은 컷은 큰 컷의 그림을 그대로 쓴다(카메라만 다르게).
나오는 것: `그림/<id>.png`(큰 컷 먼저, 그다음 작은 컷) · `교정지/`(index.html + 작은 jpg + files.json)
"""
import argparse, hashlib, json, os, sys, time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TPL = os.path.join(HERE, "콘티틀.html")
CHILD = ("The FIRST input image is the master storyboard frame of this very moment: keep its place, light, colours, art style, "
         "costume and characters. Draw a DIFFERENT shot of the same moment, not a copy of that frame. SHOT: ")


def load(path):
    C = json.load(open(path, encoding="utf-8"))
    pics = {"컷 " + c["id"] for c in C["cuts"]}
    acts, seen = {a["id"] for a in C.get("막", [])}, set()
    for c in C["cuts"]:
        if c.get("막") not in acts:
            raise SystemExit("%s: 없는 막 %r" % (c["id"], c.get("막")))
        if not c.get("prompt"):
            raise SystemExit("%s: 큰 컷에는 prompt 가 있어야 해요" % c["id"])
        for x in [c] + c.get("cuts", []):
            if x["id"] in seen:
                raise SystemExit("컷 id 가 겹쳐요: " + x["id"])
            seen.add(x["id"])
            if not x.get("sec", 0) > 0:
                raise SystemExit("%s: sec 이 있어야 해요" % x["id"])
            for r in x.get("refs", []):
                if r not in C.get("refs", {}) and not (x is not c and r in pics):
                    raise SystemExit("%s: 없는 참조 %r" % (x["id"], r))
            if x is not c and x.get("cuts"):
                raise SystemExit("%s: 작은 컷은 더 나누지 않아요" % x["id"])
    return C


def lists(C):
    """콘티 → 그리기.py 의 그림 목록 두 벌(큰 컷, 작은 컷)."""
    tone = {a["id"]: a.get("prompt", "") for a in C.get("막", [])}
    big = [{"id": c["id"], "refs": c.get("refs", []), "prompt": c["prompt"] + " " + tone[c["막"]]} for c in C["cuts"]]
    small = [{"id": s["id"], "refs": list(dict.fromkeys(["컷 " + c["id"]] + s.get("refs", []))), "prompt": CHILD + s["prompt"] + " " + tone[c["막"]]}
             for c in C["cuts"] for s in c.get("cuts", []) if s.get("prompt")]
    refs = dict(C.get("refs", {}), **{"컷 " + c["id"]: "그림/%s.png" % c["id"] for c in C["cuts"]})
    return [{"style": C.get("style", ""), "refs": refs, "items": x} for x in (big, small)]


def region(C, arg):
    """"05-06" → 그 영역 안에서 그릴 작은 컷 id. 영역이 아니면 None."""
    order = [c["id"] for c in C["cuts"]]
    a, _, b = arg.partition("-")
    if not b or arg in order or a not in order or b not in order:
        return None
    i, j = order.index(a), order.index(b)
    if i > j:
        raise SystemExit("영역은 앞 컷부터 적어 주세요: " + arg)
    ids = [s["id"] for c in C["cuts"][i:j + 1] for s in c.get("cuts", []) if s.get("prompt")]
    if not ids:
        raise SystemExit("%s 에 그릴 작은 컷이 없어요. 먼저 콘티.json 에 cuts 를 적어 주세요" % arg)
    return ids


def cmd_draw(x):
    import 그리기
    C, base = load(x.콘티), os.path.dirname(os.path.abspath(x.콘티))
    areas = [region(C, a) for a in x.컷]
    if any(areas) and x.동시 is None:                   # 영역은 한 번에
        x.동시 = min(8, max(len(a) for a in areas if a))
    x.동시 = x.동시 or 4
    x.컷 = [i for a, r in zip(x.컷, areas) for i in (r or [a])]
    known = {it["id"] for L in lists(C) for it in L["items"]}
    bad = [i for i in x.컷 if i not in known]
    if bad:
        raise SystemExit("그릴 수 없는 컷: " + ", ".join(bad))
    fail = []
    for L in lists(C):                                 # 큰 컷을 먼저 — 작은 컷이 그것을 참조한다
        L["items"] = [it for it in L["items"] if not x.컷 or it["id"] in x.컷]
        for it in [i for i in L["items"] if any(r.startswith("컷 ") and not os.path.exists(os.path.join(base, L["refs"][r])) for r in i["refs"])]:
            print(it["id"], "건너뜀: 큰 컷 그림이 아직 없어요"); L["items"].remove(it); fail.append(it["id"])
        if L["items"]:
            fail += [i for i, ok in 그리기.draw(L, base, None, x.동시, x.다시).items() if not ok]
    if fail:
        raise SystemExit("못 그린 컷: " + ", ".join(fail))


def cmd_build(x):
    C, base = load(x.콘티), os.path.dirname(os.path.abspath(x.콘티))
    out = os.path.join(base, "교정지")
    os.makedirs(out, exist_ok=True)
    files, sig = [], []

    def pic(i):
        src = os.path.join(base, "그림", i + ".png")
        if not os.path.exists(src):
            return None
        jpg = os.path.join(out, i + ".jpg")
        if not os.path.exists(jpg) or os.path.getmtime(jpg) < os.path.getmtime(src):
            im = Image.open(src).convert("RGB"); im.thumbnail((1200, 1200)); im.save(jpg, "JPEG", quality=80)
        if i + ".jpg" not in files:
            files.append(i + ".jpg"); sig.append(hashlib.sha1(open(jpg, "rb").read()).hexdigest())
        w, h = Image.open(jpg).size
        return {"src": i + ".jpg", "r": round(h / w, 4)}

    def cut(c, parent=None):
        d = {"id": c["id"], "title": c.get("title", ""), "sec": c["sec"], "cam": c.get("cam") or [[.5, .5, 1], [.5, .5, 1]],
             "text": c.get("text", []), "pic": pic(c["id"] if c.get("prompt") else parent)}
        if parent is None:
            d["막"] = c["막"]; d["cuts"] = [cut(s, c["id"]) for s in c.get("cuts", [])]
        return d

    data = {"name": C["name"], "원고": C.get("원고", ""), "막": [{"id": a["id"], "title": a["title"]} for a in C["막"]],
            "cuts": [cut(c) for c in C["cuts"]], "made": time.strftime("%Y-%m-%d %H:%M")}
    data["stamp"] = hashlib.sha1((json.dumps([data["막"], data["cuts"]], ensure_ascii=False) + "".join(sig)).encode()).hexdigest()[:6]
    page = open(TPL, encoding="utf-8").read().replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")).replace("__TITLE__", C["name"])
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page)
    json.dump(files, open(os.path.join(out, "files.json"), "w", encoding="utf-8"), ensure_ascii=False)
    leaves = [s for c in C["cuts"] for s in (c.get("cuts") or [c])]
    print("큰 컷 %d · 재생 컷 %d · %.1f초 · 그림 %d장 %.1fMB · 판본 %s" % (len(C["cuts"]), len(leaves), sum(s["sec"] for s in leaves),
          len(files), sum(os.path.getsize(os.path.join(out, f)) for f in files) / 1e6, data["stamp"]))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="일", required=True)
    d = sub.add_parser("그리기"); d.add_argument("콘티"); d.add_argument("컷", nargs="*")
    d.add_argument("--다시", action="store_true"); d.add_argument("--동시", type=int, default=None, help="기본 4, 영역은 그 컷 수만큼(최대 8)"); d.set_defaults(f=cmd_draw)
    b = sub.add_parser("만들기"); b.add_argument("콘티"); b.set_defaults(f=cmd_build)
    x = ap.parse_args()
    if x.일 == "그리기" and x.다시 and not x.컷:
        raise SystemExit("--다시 는 다시 그릴 컷을 적어 주세요")
    x.f(x)


if __name__ == "__main__":
    main()
