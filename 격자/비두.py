#!/usr/bin/env python3
"""비두로 애니메를 뽑는다. **크레딧이 나간다** — 먼저 --계산 으로 값을 본다.

    python3 격자/비두.py "<나올 영상.mp4>" 그림.png --글 "<영문 동작>" [--초 4] [--개 2] [--한도 160]
    python3 격자/비두.py "<나올 영상.mp4>" 처음.png 끝.png --글 …      처음 · 끝을 박는다(구도가 같고 동작이 하나일 때만)
    python3 격자/비두.py "<나올 영상.mp4>" 참조1.png … --참조 --글 …   그림을 참조로만 쓴다
    python3 격자/비두.py "<나올 영상.mp4>" --받기 <작업번호>            끊긴 작업을 다시 받는다(크레딧 안 나감)
  --글 에는 글 대신 .txt 경로도 된다. --개 2 면 이름-1.mp4 · 이름-2.mp4. 이미 있는 영상은 덮어쓰지 않는다.
  --자르기 위|가운데 = 16:9 가 아닌 그림에서 남길 곳(기본 가운데, 머리가 잘리면 위). 720p · 소리 없음.
  영상마다 옆에 <이름>_프레임.jpg 가 생긴다 — 올리기 전에 직접 본다.
키: 환경변수 VIDU_KEY, 없으면 macOS 키체인 VIDU_KEY. 파일 · 출력에 적지 않는다.
"""
import argparse, base64, io, json, os, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

API = os.environ.get("VIDU_API", "https://api.vidu.com/ent/v2")
WAIT = float(os.environ.get("VIDU_WAIT", 8))
COST = {("viduq3-pro", False): 20, ("viduq3-turbo", False): 11, ("viduq3", True): 12}      # (모델, 참조인가) → 720p 초당 크레딧


def key():
    k = os.environ.get("VIDU_KEY")
    if not k:
        r = subprocess.run(["security", "find-generic-password", "-s", "VIDU_KEY", "-w"], capture_output=True, text=True)
        k = r.stdout.strip()
    if not k:
        raise SystemExit("비두 키가 없어요. 환경변수나 키체인 VIDU_KEY 에 넣어 주세요")
    return k


def call(method, path, body=None):
    r = urllib.request.Request(API + path, method=method, headers={"Authorization": "Token " + key(), "Content-Type": "application/json"},
                               data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(r, timeout=180) as f:
        return json.loads(f.read())


def patient(what, tries=6):
    """받는 쪽은 잠깐 끊겨도 다시 — 크레딧은 이미 나갔다. (작업을 내는 POST 에는 쓰지 않는다: 두 번 낼 수 있다)"""
    for n in range(tries):
        try:
            return what()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
        except OSError:
            pass
        time.sleep(WAIT * (n + 1))
    raise OSError("연결이 계속 끊겨요")


def picture(path, ref, top):
    im = Image.open(path).convert("RGB")
    if ref:
        im.thumbnail((1400, 1400))
    else:
        w, h = im.size
        if w * 9 < h * 16:
            nh = w * 9 // 16; y = 0 if top else (h - nh) // 2; im = im.crop((0, y, w, y + nh))
        elif w * 9 > h * 16:
            nw = h * 16 // 9; im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        im = im.resize((1280, 720), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def fetch(task, out):
    t0 = time.time()
    while True:
        r = patient(lambda: call("GET", "/tasks/%s/creations" % task))
        if r.get("state") == "success":
            break
        if r.get("state") == "failed":
            raise OSError("비두가 못 만들었어요: %s" % (r.get("err_code") or "이유 없음"))
        if time.time() - t0 > 1200:
            raise OSError("20분이 지나도 안 끝나요")
        time.sleep(WAIT)

    def down():
        with urllib.request.urlopen(r["creations"][0]["url"], timeout=180) as f:
            return f.read()
    data = patient(down)
    with open(out + ".받는중", "wb") as f:
        f.write(data)
    os.replace(out + ".받는중", out)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", "fps=5,scale=400:-2,tile=5x8", "-frames:v", "1", "-q:v", "4", os.path.splitext(out)[0] + "_프레임.jpg"])
    print("완료 %s · %s크레딧" % (out, r.get("credits", "?")), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("영상"); ap.add_argument("그림", nargs="*"); ap.add_argument("--글"); ap.add_argument("--초", type=int, default=4)
    ap.add_argument("--개", type=int, default=1); ap.add_argument("--한도", type=int, default=160); ap.add_argument("--모델"); ap.add_argument("--참조", action="store_true")
    ap.add_argument("--자르기", choices=["위", "가운데"], default="가운데"); ap.add_argument("--계산", action="store_true"); ap.add_argument("--받기")
    x = ap.parse_args()
    base, ext = os.path.splitext(x.영상)
    if ext != ".mp4":
        raise SystemExit("나올 영상 이름은 .mp4 로 적어 주세요")
    if x.개 < 1 or x.초 < 1:
        raise SystemExit("--개 와 --초 는 1 이상이에요")
    outs = [x.영상] if x.개 == 1 or x.받기 else ["%s-%d.mp4" % (base, i + 1) for i in range(x.개)]
    for o in outs:
        if os.path.exists(o):
            raise SystemExit("이미 있어요(덮어쓰지 않아요): " + o)
    if x.받기:
        try:
            return fetch(x.받기, outs[0])
        except OSError as e:
            raise SystemExit("못 받았어요: %s" % e)
    if not x.그림 or not x.글 or (not x.참조 and len(x.그림) > 2):
        raise SystemExit("그림(1장, 또는 처음 · 끝 2장, 참조면 여러 장)과 --글 이 있어야 해요")
    model = x.모델 or ("viduq3" if x.참조 else "viduq3-pro")
    if (model, x.참조) not in COST:
        raise SystemExit("값을 모르는 모델이에요: %s (아는 것: %s)" % (model, ", ".join(m for m, r in COST if r == x.참조)))
    total = COST[model, x.참조] * x.초 * x.개
    print("%s · %d초 × %d개 = %d크레딧" % (model, x.초, x.개, total), flush=True)
    if x.계산:
        return
    if total > x.한도:
        raise SystemExit("한도 %d크레딧을 넘어요. 사람에게 묻고 --한도 를 올려 주세요" % x.한도)
    text = open(x.글, encoding="utf-8").read().strip() if x.글.endswith(".txt") else x.글
    mode = "reference2video" if x.참조 else "img2video" if len(x.그림) == 1 else "start-end2video"
    body = {"model": model, "images": [picture(p, x.참조, x.자르기 == "위") for p in x.그림], "prompt": text, "duration": x.초, "resolution": "720p", "audio": False}
    if x.참조:
        body["aspect_ratio"] = "16:9"
    os.makedirs(os.path.dirname(os.path.abspath(x.영상)), exist_ok=True)

    def one(out):
        task = None
        try:
            task = call("POST", "/" + mode, body)["task_id"]
            print("맡김 %s · 작업번호 %s" % (out, task), flush=True)
            fetch(task, out); return True
        except urllib.error.HTTPError as e:
            why = "HTTP %d %s" % (e.code, e.read().decode("utf-8", "replace")[:300])
        except (OSError, KeyError, ValueError) as e:
            why = str(e)
        print("실패 %s: %s%s" % (out, why, "\n  다시 받기: --받기 " + task if task else ""), flush=True); return False
    with ThreadPoolExecutor(4) as ex:
        ok = list(ex.map(one, outs))
    sys.exit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
