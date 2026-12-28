#!/usr/bin/env python3
"""그림 목록(json)의 장면을 코덱스(codex exec, ChatGPT 로그인)로 그린다. 슬롭스튜디오 그리기.py 의 코덱스 호출을 가져왔다.

    python3 격자/그리기.py "<작품>/그림목록.json" [id ...] [--동시 3] [--다시] [--api]

그림목록.json
  {"style": "<모든 장면에 붙는 영문 그림 규칙>",
   "refs":  {"사피르": "<참조 그림 경로>", ...},          # 경로는 그림목록.json 폴더 기준 또는 절대
   "items": [{"id": "s01", "prompt": "<영문 장면>", "refs": ["사피르"], "size": "1536x1024"}, ...]}
결과는 그림목록.json 옆 `그림/<id>.png`. 있으면 건너뛴다(--다시 면 다시 — 새 그림이 나온 뒤에만 옛 것을 그 옆 `쓰레기통/그림/` 으로).
--api = 코덱스 사용량이 떨어졌을 때만 쓰는 길: OpenAI 그림 API(**돈이 나간다**, 한 장에 약 0.05~0.08달러. 쓴 값을 찍는다). 키는 키체인 OPENAI_KEY.
코덱스 CLI 가 있어야 한다(경로는 환경변수 CODEX 로도 줄 수 있다).
"""
import argparse, base64, io, json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

CODEX = os.environ.get("CODEX") or shutil.which("codex") or os.path.expanduser("~/.local/bin/codex")


def call_codex(images, prompt, size, out_path):
    work = tempfile.mkdtemp(prefix="codex-비디오-")
    W_, H_ = map(int, size.split("x"))
    orient = "square" if W_ == H_ else ("landscape" if W_ > H_ else "portrait")
    head = ("Generate ONE image (%s %s) with your image generation tool, then save it in the current working directory as 'out.png'. "
            "Do not modify or create any other file.%s\n\n"
            % (orient, size, " Pass the attached images to the image generation tool as input images, in order." if images else
               " There are no input images; generate from the text alone."))
    pf = os.path.join(work, "prompt.txt")
    open(pf, "w", encoding="utf-8").write(head + prompt + "\n")
    cmd = [CODEX, "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", work]
    for i, im in enumerate(images):
        dst = os.path.join(work, "in%d%s" % (i, os.path.splitext(im)[1] or ".png"))
        shutil.copy(im, dst); cmd += ["-i", dst]
    cmd += ["-o", os.path.join(work, "last.txt"), "-"]
    for n in range(2):
        try:
            run = subprocess.run(cmd, stdin=open(pf, encoding="utf-8"), capture_output=True, timeout=1500, text=True)
        except subprocess.TimeoutExpired:
            print("  시간 초과, 다시", flush=True); continue
        out = os.path.join(work, "out.png")
        if os.path.exists(out):
            g = Image.open(out).convert("RGB")
            if g.size != (W_, H_):
                g = g.resize((W_, H_), Image.LANCZOS)
            g.save(out_path)
            return True
        last = open(os.path.join(work, "last.txt"), encoding="utf-8").read()[-300:] if os.path.exists(os.path.join(work, "last.txt")) else ""
        last += " " + ((run.stderr or "") + (run.stdout or ""))[-400:]
        if "usage limit" in last.lower() or "사용량" in last:
            print("  코덱스 사용량 한도:", last.strip()[:200], flush=True); return False
        print("  그림을 안 남김, 다시:", last.strip()[:200], flush=True)
    return False


API_MODEL = os.environ.get("GRIM_MODEL", "gpt-image-2.6-sunburst")
RATE = {"image": 8e-6, "text": 5e-6, "out": 30e-6}      # 토큰 하나에 몇 달러


def call_api(images, prompt, size, out_path):
    """OpenAI 그림 API 로 한 장. 쓴 달러를 돌려준다(못 그리면 None). 실패를 저절로 되풀이하지 않는다 — 돈이 나간다."""
    k = subprocess.run(["security", "find-generic-password", "-s", "OPENAI_KEY", "-w"], capture_output=True, text=True).stdout.strip() or os.environ.get("OPENAI_API_KEY", "")
    if not k:
        raise SystemExit("OpenAI 키가 없어요. 키체인 OPENAI_KEY 에 넣어 주세요")
    body = {"model": API_MODEL, "prompt": prompt, "size": size, "quality": "high", "output_format": "png"}
    if images:
        body["images"] = []
        for p in images:
            im = Image.open(p).convert("RGB"); im.thumbnail((1536, 1536)); b = io.BytesIO(); im.save(b, "JPEG", quality=93)
            body["images"].append({"image_url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()})
    q = urllib.request.Request("https://api.openai.com/v1/images/" + ("edits" if images else "generations"), data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(q, timeout=600) as f:
            d = json.loads(f.read())
    except urllib.error.HTTPError as e:
        print("  API 오류 %d:" % e.code, e.read().decode("utf-8", "replace")[:300].replace(k, "***"), flush=True); return None
    except (urllib.error.URLError, TimeoutError) as e:
        print("  API 연결 실패:", e, flush=True); return None
    Image.open(io.BytesIO(base64.b64decode(d["data"][0]["b64_json"]))).convert("RGB").save(out_path)
    u = d.get("usage", {}); i = u.get("input_tokens_details", {})
    return i.get("image_tokens", 0) * RATE["image"] + i.get("text_tokens", 0) * RATE["text"] + u.get("output_tokens", 0) * RATE["out"]


def draw(L, base, ids=None, 동시=3, 다시=False, api=False):
    """그림 목록(dict)을 base/그림/<id>.png 로 그린다. {id: 됐는지} 를 돌려준다. 콘티.py 도 이것을 쓴다."""
    out_dir = os.path.join(base, "그림")
    os.makedirs(out_dir, exist_ok=True)
    rp = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    todo = [it for it in L["items"] if (not ids or it["id"] in ids)]

    def one(it):
        out = os.path.join(out_dir, it["id"] + ".png")
        if os.path.exists(out) and not 다시:
            return it["id"], "있음", True
        refs = [rp(L["refs"][r]) for r in it.get("refs", [])]
        prompt = L.get("style", "") + "\n\n" + it["prompt"]
        if it.get("refs"):
            prompt += "\n\nReference images, in order: " + ", ".join(
                "%d = %s (keep this character's design identical)" % (i + 1, r) for i, r in enumerate(it["refs"]))
        t0 = time.time()
        new = out + ".새.png"                          # 새 그림이 나온 뒤에만 옛 것을 쓰레기통으로(실패해도 옛 그림은 남는다)
        cost = call_api(refs, prompt, it.get("size", "1536x1024"), new) if api else None
        ok = cost is not None if api else call_codex(refs, prompt, it.get("size", "1536x1024"), new)
        if ok:
            if os.path.exists(out):
                trash = os.path.join(base, "쓰레기통", "그림")
                os.makedirs(trash, exist_ok=True)
                shutil.move(out, os.path.join(trash, "%s_%s.png" % (it["id"], time.strftime("%m%d-%H%M%S"))))
            shutil.move(new, out)
        return it["id"], ("완료 %d초" % (time.time() - t0) + (" · %.3f달러" % cost if api else "")) if ok else "실패", ok

    done = {}
    with ThreadPoolExecutor(max_workers=동시) as ex:
        for i, msg, ok in ex.map(one, todo):
            print(i, msg, flush=True)
            done[i] = ok
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("list")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--동시", type=int, default=3)
    ap.add_argument("--다시", action="store_true")
    ap.add_argument("--api", action="store_true")
    x = ap.parse_args()
    draw(json.load(open(x.list, encoding="utf-8")), os.path.dirname(os.path.abspath(x.list)), x.ids, x.동시, x.다시, x.api)


if __name__ == "__main__":
    main()
