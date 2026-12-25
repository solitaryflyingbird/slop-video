#!/usr/bin/env python3
"""격자 시험 — python3 격자/시험.py : 색칠한 그림과 시험 영상으로 만들고, 폰 크기 크롬에서 밀고 눌러 본다."""
import json, os, shutil, subprocess, sys, tempfile
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
d = tempfile.mkdtemp()
try:
    os.makedirs(os.path.join(d, "그림"))
    for n, c in (("01", "navy"), ("02", "purple"), ("02a", "teal"), ("03", "maroon")):
        Image.new("RGB", (1536, 1024), c).save(os.path.join(d, "그림", n + ".png"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=640x360:d=2:r=24", "-pix_fmt", "yuv420p", os.path.join(d, "시험.mp4")], check=True)
    cut = lambda i, **k: dict({"id": i, "막": "1", "title": "컷 " + i, "sec": 1.5, "text": ["글 " + i], "prompt": "p"}, **k)
    conti = {"name": "격자 시험", "style": "S", "refs": {}, "막": [{"id": "1", "title": "막", "prompt": "blue"}], "cuts": [cut("01"), cut("02", cuts=[{"id": "02a", "sec": 1, "prompt": "p", "text": ["작은"]}, {"id": "02b", "sec": 1, "text": []}], 안=[
        {"id": "02-2", "title": "한 컷", "큰컷": True}, {"id": "02-3", "title": "영상", "영상": "시험.mp4"}, {"id": "02-4", "title": "뒤쪽만", "영상": "시험.mp4", "구간": [0.5, 1.7]}]), cut("03")]}
    p = os.path.join(d, "콘티.json"); json.dump(conti, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(HERE, "격자.py"), p], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr)
    if "자리 3 · 안 6 · 길 4가지" not in r.stdout:
        raise SystemExit("✗ 만들기")
    sys.exit(subprocess.run(["node", os.path.join(HERE, "시험.js"), os.path.join(d, "격자", "index.html")]).returncode)
finally:
    shutil.rmtree(d, ignore_errors=True)
