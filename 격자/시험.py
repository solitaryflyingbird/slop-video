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
    # 그리는 순서 · 참조 · 겹친 id(코덱스는 부르지 않는다)
    sys.path.insert(0, HERE); import 콘티 as K, 그리기
    C = K.load(p); big, small = K.lists(C)
    assert [i["id"] for i in big["items"]] == ["01", "02", "03"] and [i["id"] for i in small["items"]] == ["02a"], "큰 컷 먼저, 그다음 작은 컷"
    assert small["items"][0]["refs"][0] == "컷 02" and small["refs"]["컷 02"] == "그림/02.png", "작은 컷은 큰 컷 그림을 첫 참조로"
    assert K.region(C, "01-02") == ["02a"] and K.region(C, "02") is None and callable(그리기.draw), "영역"
    q = os.path.join(d, "겹침.json"); json.dump(dict(conti, cuts=[conti["cuts"][0]] * 2), open(q, "w", encoding="utf-8"), ensure_ascii=False)
    try:
        K.load(q); raise AssertionError("겹친 id 를 못 잡음")
    except SystemExit as e:
        assert "겹쳐요" in str(e)
    # 비두: 가짜 서버로(크레딧 안 나감). 첫 확인은 일부러 500 을 내서 다시 묻는지 본다
    import http.server, threading
    got = {"post": [], "auth": set(), "get": 0}
    class Fake(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def say(self, b, code=200):
            self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_POST(self):
            got["auth"].add(self.headers["Authorization"]); got["post"].append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))); self.say(json.dumps({"task_id": "t%d" % len(got["post"])}).encode())
        def do_GET(self):
            if self.path == "/v.mp4": return self.say(open(os.path.join(d, "시험.mp4"), "rb").read())
            got["get"] += 1
            if got["get"] == 1: return self.say(b"", 500)
            self.say(json.dumps({"state": "success", "credits": 80, "creations": [{"url": "http://127.0.0.1:%d/v.mp4" % sv.server_port}]}).encode())
    sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=sv.serve_forever, daemon=True).start()
    env = dict(os.environ, VIDU_API="http://127.0.0.1:%d" % sv.server_port, VIDU_KEY="비밀-abc".encode("ascii", "ignore").decode(), VIDU_WAIT="0.05"); g1, g2 = os.path.join(d, "그림", "01.png"), os.path.join(d, "그림", "02.png")
    vidu = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, "비두.py")] + list(a), capture_output=True, text=True, env=env)
    v = os.path.join(d, "뽑음.mp4")
    r = vidu(v, g1, "--글", "move", "--개", "2", "--계산"); assert "160크레딧" in r.stdout and not got["post"], "계산만"
    r = vidu(v, g1, "--글", "move", "--개", "4"); assert r.returncode and "한도" in r.stderr and not got["post"], "한도를 넘으면 안 맡김"
    r = vidu(v, g1, "--글", "move", "--개", "2"); assert r.returncode == 0 and len(got["post"]) == 2 and all(os.path.exists(os.path.join(d, "뽑음-%d%s" % (i, e))) for i in (1, 2) for e in (".mp4", "_프레임.jpg")), r.stdout + r.stderr
    assert got["post"][0][0] == "/img2video" and got["post"][0][1]["duration"] == 4 and got["auth"] == {"Token -abc"} and "-abc" not in r.stdout + r.stderr, "맡긴 내용 · 키가 출력에 없음"
    r = vidu(v, g1, "--글", "move", "--개", "2"); assert r.returncode and "이미 있어요" in r.stderr and len(got["post"]) == 2, "덮어쓰지 않음"
    r = vidu(v, g1, g2, "--글", "move"); assert r.returncode == 0 and got["post"][-1][0] == "/start-end2video" and len(got["post"][-1][1]["images"]) == 2, r.stdout + r.stderr
    n = len(got["post"]); r = vidu(os.path.join(d, "다시.mp4"), "--받기", "t1"); assert r.returncode == 0 and len(got["post"]) == n, "다시 받기는 새로 맡기지 않음"
    print("비두: 통과")
    r = subprocess.run([sys.executable, os.path.join(HERE, "격자.py"), p], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr)
    if "자리 3 · 안 6 · 길 4가지" not in r.stdout:
        raise SystemExit("✗ 만들기")
    sys.exit(subprocess.run(["node", os.path.join(HERE, "시험.js"), os.path.join(d, "격자", "index.html")]).returncode)
finally:
    shutil.rmtree(d, ignore_errors=True)
