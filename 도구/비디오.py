#!/usr/bin/env python3
"""슬롭비디오 — 원고(md)를 비트 N개로 나눠 영상을 만들고, 비트마다 보고 고칠 수 있는 교정지를 만든다.

    python3 도구/비디오.py "<원고.md>" --곡 <곡.mp3> [--이름 <작품 이름>] [--폴더 <작품을 둘 곳>]
                          [--목소리 <타입캐스트 voice_id> --동시 4] [--속도 5.5]

설계(사용자 노트, 2026-12-11)
  1. 비디오를 N개의 비트로 나눈다          — 원고의 비트(+***+) = 영상의 비트
  2. 각 비트 부분 재생 가능 (통째 재생도)    — 비트마다 클립 한 개, 교정지에서 이어 틀면 통째
  3. 각 비트 단위 수정 요구 가능            — 교정지의 비트 칸 → 보내기(db + 댓글 알림)

원고 규칙(슬롭라이터 원고 그대로)
  - 머리말 뒤 `---` 다음이 본문, 비트 사이는 `+***+`.
  - `[화면] …` 문단은 건너뛴다(사람용 지시). `![설명](경로)` 문단은 그림(경로는 원고 폴더 기준).
  - 나머지 문단은 내레이션 = 자막. `(… 초안 / 정할 것 / 확인할 것 …)` 괄호는 자막에서 뺀다.
  - 비트 제목은 원고 옆 `비트표.json` 이 있으면 거기서.

나오는 것 — `--폴더`(기본: 원고 옆) 안 `<작품 이름>/`
  비트.json            비트 · 장면 · 시간 (정본은 원고, 이것은 만들 때마다 다시 쓴다)
  교정지/              index.html + 통째 영상 full.mp4(720p) + full.jpg — 비트는 그 안의 시각으로 찾아간다. 발행 목록은 교정지/files.json
  완성/<이름>.mp4      1080p 통째 영상(BGM) · 완성/<이름>.srt 자막
  작업/                장면 그림 · 비트별 무음 영상(다시 만들 때 덮어쓴다)

목소리: `--목소리` 를 주면 타입캐스트(키는 환경변수 TK)로 문장마다 음성 하나, 자막 길이 = 음성 길이.
         주지 않으면 자막 길이는 음절 수 ÷ 속도.
BGM: `--곡` 에 mp3 경로. 이름만 주면 환경변수 SLOP_BGM 폴더(없으면 이 저장소 `음악/`)의 <이름>.mp3.
     목소리가 있으면 BGM 은 목소리에 맞춰 줄어든다(사이드체인). 곡의 출처 표기는 올리는 사람 몫.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # 슬롭비디오
TPL = os.path.join(HERE, "도구", "교정지틀.html")
TRACKS = os.environ.get("SLOP_BGM") or os.path.join(HERE, "음악")
W, H, PIC_H = 1920, 1080, 900
BG = (16, 24, 20)
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
IMG_RE = re.compile(r"^!\[(.*?)\]\((.+?)\)$")
LEAD, TAIL = 1.2, 3.5
CLIP_W, CLIP_H = 1280, 720


def sh(*a):
    subprocess.run(list(a), check=True)


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())


# ── 1. 원고 → 비트 ────────────────────────────────────────────────────────
def parse(md):
    body = md.split("\n\n---\n\n", 1)[1]
    beats = []
    for b in body.split("\n\n+***+\n\n"):
        items = []
        for p in re.split(r"\n\s*\n", b.strip()):
            p = p.strip()
            if not p or p.startswith("[화면]"):
                continue
            m = IMG_RE.match(p)
            if m:
                items.append(("img", m.group(2)))
                continue
            p = re.sub(r"\s*\((?:[^()]*?(?:초안|정할 것|확인할 것)[^()]*?)\)", "", p)
            p = re.sub(r"\s*\n\s*", " ", p).strip()
            if p:
                items.append(("say", p))
        beats.append(items)
    return beats


def syllables(t):
    return len(re.findall(r"[가-힣A-Za-z0-9]", t))


def sentences(p):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", p) if s.strip()]


def wrap(text, font, maxw):
    lines, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if cur and font.getlength(t) > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    if len(lines) == 2:                       # 두 줄이면 길이를 고르게
        ws, best = text.split(" "), None
        for i in range(1, len(ws)):
            a, b = " ".join(ws[:i]), " ".join(ws[i:])
            la, lb = font.getlength(a), font.getlength(b)
            if la <= maxw and lb <= maxw and (best is None or abs(la - lb) < best[0]):
                best = (abs(la - lb), [a, b])
        if best:
            lines = best[1]
    return lines


def chunks(s, font, maxw):
    """자막 한 장 = 두 줄까지. 넘치면 띄어쓰기에서 나눈다."""
    cur, res = [], []
    for w in s.split(" "):
        if cur and len(wrap(" ".join(cur + [w]), font, maxw)) > 2:
            res.append(" ".join(cur)); cur = [w]
        else:
            cur.append(w)
    if cur:
        res.append(" ".join(cur))
    return res


READ = [("TRPG", "티알피지"), ("RPG", "알피지"), ("Claude Code", "클로드 코드"), ("AI", "에이아이"), ("Ai", "에이아이"),
        ("UI", "유아이"), ("CSV", "씨에스브이"), ("100%", "백 퍼센트"), ("ㅅㄱ", "수고"), ("$", "")]   # 자막은 그대로, 읽는 소리만


def reading(t):
    for a, b in READ:
        t = t.replace(a, b)
    return t


VOICE = {"id": "", "work": ""}          # main 이 채운다. id 가 비면 목소리 없이(음절 ÷ 속도)


def tts(text, prev, nxt):
    """타입캐스트 ssfm-v30 으로 문장 하나 → 48k 모노 wav. 같은 문장 · 앞뒤면 다시 만들지 않는다. 키는 환경변수 TK."""
    import urllib.request, urllib.error
    body = {"voice_id": VOICE["id"], "text": reading(text), "model": "ssfm-v30", "language": "kor",
            "prompt": {"emotion_type": "smart", "previous_text": reading(prev)[-300:], "next_text": reading(nxt)[:300]},
            "output": {"audio_format": "wav", "target_lufs": -16}}
    h = hashlib.sha1(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:14]
    d = os.path.join(VOICE["work"], "tts"); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, h + ".wav")
    if os.path.exists(out):
        return out
    req = urllib.request.Request("https://api.typecast.ai/v1/text-to-speech", data=json.dumps(body).encode(),
                                 headers={"X-API-KEY": os.environ["TK"], "Content-Type": "application/json"})
    for n in range(10):                        # 429(너무 많음)면 점점 길게 기다렸다 다시
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                open(out + ".raw", "wb").write(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) or n == 9:
                raise SystemExit("타입캐스트 거절 %d: %s" % (e.code, e.read()[:200]))
            time.sleep(min(60, 4 * 2 ** n) if e.code == 429 else 3)
    time.sleep(0.6)
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", out + ".raw", "-af",
       "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
       "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", out)
    os.remove(out + ".raw")
    return out


def plan(beats, font, speed):
    """비트마다 장면 목록 [(그림, 자막, 길이, 목소리 파일|None)].
    목소리가 있으면 문장 = 음성 하나, 문장 길이 = 음성 길이(자막 조각에는 음절 비율로 나눔). 없으면 음절 ÷ 속도.
    그림이 연달아 있으면 뒤 내레이션 시간을 고르게 나눈다."""
    allsent = [s for items in beats for k, t in items if k == "say" for s in sentences(t)]
    jobs = {}
    if VOICE["id"]:
        from concurrent.futures import ThreadPoolExecutor
        args = [(s, allsent[i - 1] if i else "", allsent[i + 1] if i + 1 < len(allsent) else "") for i, s in enumerate(allsent)]
        with ThreadPoolExecutor(VOICE.get("동시", 1)) as ex:
            for a, f in zip(args, ex.map(lambda x: tts(*x), args)):
                jobs[a] = f
        order = iter(args)

    def say(s):
        cs = chunks(s, font, W - 160)
        if not VOICE["id"]:
            return [[c, max(1.4, syllables(c) / speed) + 0.25, None] for c in cs]
        f = jobs[next(order)]
        L = dur(f)
        tot = sum(max(1, syllables(c)) for c in cs)
        out = [[c, L * max(1, syllables(c)) / tot, None] for c in cs]
        out[0][2] = f
        out[-1][1] += 0.3
        return out

    out, cur_pic = [], None
    for bi, items in enumerate(beats):
        shots, i = [], 0
        while i < len(items):
            if items[i][0] == "img":
                run = []
                while i < len(items) and items[i][0] == "img":
                    run.append(items[i][1]); i += 1
                ps = []
                while i < len(items) and items[i][0] == "say":
                    for s in sentences(items[i][1]):
                        ps += say(s)
                    if ps:
                        ps[-1][1] += 0.35
                    i += 1
                ps = ps or [["", 2.5, None]]
                for j, (c, d, f) in enumerate(ps):
                    shots.append([run[min(len(run) - 1, j * len(run) // len(ps))], c, d, f])
                cur_pic = run[-1]
            else:
                for s in sentences(items[i][1]):
                    shots += [[cur_pic, c, d, f] for c, d, f in say(s)]
                shots[-1][2] += 0.35
                i += 1
        if not shots:
            shots = [[cur_pic, "", 2.0, None]]
        if bi == 0:
            shots.insert(0, [shots[0][0], "", LEAD, None])
        shots[-1][2] += 0.8
        if bi == len(beats) - 1:
            shots.append([cur_pic, "", TAIL, None])
        out.append(shots)
    return out


# ── 2. 그림 ──────────────────────────────────────────────────────────────
def load_font():
    for idx in range(16):
        try:
            f = ImageFont.truetype(FONT, 46, index=idx)
        except OSError:
            break
        n = " ".join(f.getname())
        if "Bold" in n and "Extra" not in n:
            return f
    return ImageFont.truetype(FONT, 46)


def frame(pic, text, font, full=False, tag=""):
    """full 이면 그림이 화면을 꽉 채우고(장면 그림) 자막은 아래 어둠 띠 위에 얹는다.
    아니면 위 900px 에 그림(표 · 카드)을 맞춰 넣고 아래 띠에 자막."""
    if full and pic is not None:
        c = pic.copy()
        band = Image.new("L", (1, 260))
        for y in range(260):
            band.putpixel((0, y), int(200 * (y / 259) ** 1.6))
        shade = Image.new("RGB", (W, 260), (0, 0, 0))
        c.paste(shade, (0, H - 260), band.resize((W, 260)))
    else:
        c = Image.new("RGB", (W, H), BG)
        if pic is not None:
            c.paste(pic, ((W - pic.width) // 2, (PIC_H - pic.height) // 2))
    if tag:                                    # 왼쪽 위 작은 표시(예: 캐릭터 그림은 예시)
        d0 = ImageDraw.Draw(c, "RGBA")
        tf = ImageFont.truetype(FONT, 30, index=0)
        tw = tf.getlength(tag)
        d0.rounded_rectangle((36, 32, 36 + tw + 36, 32 + 52), radius=14, fill=(0, 0, 0, 150))
        d0.text((54, 40), tag, font=tf, fill=(255, 255, 255))
    if text:
        d = ImageDraw.Draw(c)
        lines = wrap(text, font, W - 160)
        lh = font.size + 14
        y0 = (H - 40 - lh * len(lines)) if full else (PIC_H + (H - PIC_H - lh * len(lines)) // 2 + 2)
        for i, ln in enumerate(lines):
            d.text(((W - font.getlength(ln)) / 2, y0 + i * lh), ln, font=font,
                   fill=(245, 247, 244), stroke_width=3 if full else 2, stroke_fill=(0, 0, 0))
    return c


def is_scene(path):
    """장면 그림(꽉 채움) — 경로에 「그림/」 폴더가 들어 있으면."""
    return bool(path) and "/그림/" in "/" + path.replace("\\", "/")


def ts(t):
    h, t = divmod(t, 3600); m, s = divmod(t, 60)
    return "%02d:%02d:%06.3f" % (h, m, s)


# ── 3. BGM ───────────────────────────────────────────────────────────────
def bgm_bed(song, L, out, target):
    d = dur(song)
    o = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", song, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    lufs = float([l for l in o.splitlines() if l.strip().startswith("I:")][-1].split()[1])
    sd = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", song, "-af", "silencedetect=n=-40dB:d=1",
                         "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(l.split()[-1]) for l in sd.splitlines() if "silence_start" in l]
    use = (st[-1] if st and st[-1] > d - 15 else d) - 0.3
    n, tot = 1, use
    while tot < L + 1:
        n += 1; tot += use - 4
    fc = "".join("[%d:a]atrim=0:%.2f,asetpts=PTS-STARTPTS[s%d];" % (i, use, i) for i in range(n))
    c = "s0"
    for i in range(1, n):
        fc += "[%s][s%d]acrossfade=d=4:c1=tri:c2=tri[x%d];" % (c, i, i); c = "x%d" % i
    fc += ("[%s]aresample=48000,volume=%.1fdB,atrim=0:%.3f,afade=t=in:d=2.5,afade=t=out:st=%.3f:d=3.5,"
           "alimiter=limit=0.89:level=false[a]") % (c, target - lufs, L, L - 3.5)
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *sum([["-i", song] for _ in range(n)], []),
       "-filter_complex", fc, "-map", "[a]", "-c:a", "pcm_s16le", out)


# ── 4. 만들기 ─────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--곡", required=True, help="BGM mp3 경로 또는 이름(SLOP_BGM 폴더)")
    ap.add_argument("--속도", type=float, default=5.5, help="초당 음절(목소리 가정)")
    ap.add_argument("--bgm-lufs", type=float, default=-20.0)
    ap.add_argument("--이름", default="")
    ap.add_argument("--폴더", default="", help="작품 폴더를 만들 곳(기본: 원고 옆)")
    ap.add_argument("--목소리", default="", help="타입캐스트 voice_id (키는 환경변수 TK)")
    ap.add_argument("--동시", type=int, default=1, help="목소리 동시 요청 수(무료 1, 라이트 5)")
    x = ap.parse_args()

    md_path = os.path.abspath(x.md)
    src = os.path.dirname(md_path)
    base = os.path.splitext(os.path.basename(md_path))[0]
    name = x.이름 or base
    proj = os.path.join(os.path.abspath(x.폴더) if x.폴더 else src, name)
    song = x.곡 if os.path.exists(x.곡) else os.path.join(TRACKS, x.곡 + ".mp3")   # 경로를 주면 그 파일
    if not os.path.exists(song):
        raise SystemExit("곡이 없어요: %s" % x.곡)
    if x.목소리 and not os.environ.get("TK"):
        raise SystemExit("목소리를 쓰려면 환경변수 TK 에 타입캐스트 키를 넣어 주세요")
    work, proof, done = (os.path.join(proj, d) for d in ("작업", "교정지", "완성"))
    for d in (work, proof, done, os.path.join(work, "틀")):
        os.makedirs(d, exist_ok=True)

    VOICE["id"], VOICE["work"], VOICE["동시"] = x.목소리, work, x.동시
    md = open(md_path, encoding="utf-8").read()
    beats = parse(md)
    titles = {}
    bt = os.path.join(src, "비트표.json")
    if os.path.exists(bt):
        titles = json.load(open(bt, encoding="utf-8")).get(os.path.basename(md_path), {})
    font = load_font()
    shots = plan(beats, font, x.속도)

    mp = os.path.join(proj, "표시.json")              # 그림 경로 일부 → 왼쪽 위 표시
    marks = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    # 장면 그림 (같은 그림 · 자막은 한 번만)
    cache, fr = {}, {}
    def frame_of(pic, text):
        mt = os.path.getmtime(os.path.join(src, pic)) if pic else 0      # 그림을 다시 그리면 새로 만든다
        tag = next((v for k_, v in marks.items() if pic and not k_.startswith("_") and k_ in pic), "")
        k = hashlib.sha1(("%s\n%s\n%s\n%s" % (pic, mt, text, tag)).encode()).hexdigest()[:16]
        p = os.path.join(work, "틀", k + ".png")
        if not os.path.exists(p):
            if pic not in cache:
                if pic and is_scene(pic):          # 꽉 채움: 가로를 맞추고 위쪽 40% 기준으로 자른다
                    im = Image.open(os.path.join(src, pic)).convert("RGB")
                    r = max(W / im.width, H / im.height)
                    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
                    top = int((im.height - H) * 0.4); left = (im.width - W) // 2
                    cache[pic] = im.crop((left, top, left + W, top + H))
                elif pic:
                    im = Image.open(os.path.join(src, pic)).convert("RGB")
                    r = min(W / im.width, PIC_H / im.height)
                    cache[pic] = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
                else:
                    cache[pic] = None
            frame(cache[pic], text, font, full=is_scene(pic), tag=tag).save(p)
        return p

    info, subs, t, voice_at = [], [], 0.0, []
    silent = []
    for bi, ss in enumerate(shots):
        bid = "b%02d" % (bi + 1)
        lst, start, lines = [], t, []
        for pic, text, d, vf in ss:
            if vf:
                voice_at.append((t, vf))
            p = frame_of(pic, text)
            lst.append("file '%s'\nduration %.3f\n" % (p, d))
            if text:
                subs.append((t, t + d - 0.2, text)); lines.append({"t": round(t - start, 3), "d": round(d, 3), "text": text})
            t += d
        lst.append("file '%s'\n" % frame_of(ss[-1][0], ss[-1][1]))
        lp = os.path.join(work, bid + ".txt")
        open(lp, "w", encoding="utf-8").write("".join(lst))
        out = os.path.join(work, bid + "_무음.mp4")
        sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lp,
           "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-t", "%.3f" % (t - start), out)
        silent.append(out)
        ttl = (titles.get("%02d" % (bi + 1)) or {}).get("title") or (lines[0]["text"][:16] if lines else bid)
        info.append({"id": bid, "title": ttl, "start": round(start, 3), "dur": round(t - start, 3),
                     "pics": sorted({s[0] for s in ss if s[0]}, key=[s[0] for s in ss].index), "subs": lines})
        print("  %s  %5.1f초  %s" % (bid, t - start, ttl))

    # 통째: 무음 이어 붙이기 + BGM
    cl = os.path.join(work, "비트목록.txt")
    open(cl, "w", encoding="utf-8").write("".join("file '%s'\n" % s for s in silent))
    full_silent = os.path.join(work, "통째_무음.mp4")
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", cl, "-c", "copy", full_silent)
    L = dur(full_silent)
    bed = os.path.join(work, "BGM.wav")
    bgm_bed(song, L, bed, x.bgm_lufs)
    if voice_at:                               # 내레이션 트랙: 문장 음성을 제 시각에 놓는다
        import wave, array
        rate = 48000
        buf = array.array("h", bytes(int(L * rate) * 2 + 2))
        for t0, f in voice_at:
            w = wave.open(f); pcm = array.array("h", w.readframes(w.getnframes())); w.close()
            i0 = int(t0 * rate)
            n = min(len(pcm), len(buf) - i0)
            buf[i0:i0 + n] = pcm[:n]
        narr = os.path.join(work, "내레이션.wav")
        w = wave.open(narr, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(buf.tobytes()); w.close()
        mixed = os.path.join(work, "섞음.wav")
        sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", narr, "-i", bed, "-filter_complex",
           "[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v][k];[1:a]volume=-7dB[b];"
           "[b][k]sidechaincompress=threshold=0.02:ratio=5:attack=120:release=900[duck];"
           "[v][duck]amix=inputs=2:normalize=0,alimiter=limit=0.89:level=false[a]", "-map", "[a]", "-c:a", "pcm_s16le", mixed)
        bed = mixed
    final = os.path.join(done, name + ".mp4")
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", full_silent, "-i", bed, "-map", "0:v", "-map", "1:a",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", "%.3f" % L, final)
    with open(os.path.join(done, name + ".srt"), "w", encoding="utf-8") as f:
        for n, (a, b, c) in enumerate(subs, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (n, ts(a).replace(".", ","), ts(b).replace(".", ","), c))

    # 교정지용 통째 영상 하나(720p) — 비트는 그 안의 시각으로 찾아간다(클립을 갈아 끼우지 않아 끊기지 않는다)
    files = ["full.mp4", "full.jpg"]
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", full_silent, "-i", bed, "-map", "0:v", "-map", "1:a",
       "-vf", "scale=%d:%d" % (CLIP_W, CLIP_H), "-c:v", "libx264", "-preset", "medium", "-crf", "28", "-tune", "animation",
       "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-t", "%.3f" % L,
       os.path.join(proof, "full.mp4"))
    sh("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % min(L - 0.1, 2.0), "-i", full_silent,
       "-frames:v", "1", "-vf", "scale=1280:720", "-q:v", "4", os.path.join(proof, "full.jpg"))
    for f in os.listdir(proof):                    # 옛 판의 비트 클립 · 포스터는 쓰레기통으로
        if re.fullmatch(r"b\d+\.(mp4|jpg)", f):
            os.makedirs(os.path.join(proj, "쓰레기통"), exist_ok=True)
            shutil.move(os.path.join(proof, f), os.path.join(proj, "쓰레기통", f))

    stamp = hashlib.sha1((json.dumps(info, ensure_ascii=False) + "".join(sorted(os.listdir(os.path.join(work, "틀"))))).encode()).hexdigest()[:6]
    data = {"name": name, "원고": os.path.basename(md_path), "곡": os.path.basename(x.곡), "속도": x.속도, "stamp": stamp,
            "made": time.strftime("%Y-%m-%d %H:%M"), "len": round(L, 3), "full": "full.mp4", "poster": "full.jpg", "beats": info}
    json.dump(data, open(os.path.join(proj, "비트.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    page = open(TPL, encoding="utf-8").read().replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    page = page.replace("__TITLE__", name)
    open(os.path.join(proof, "index.html"), "w", encoding="utf-8").write(page)
    json.dump(files, open(os.path.join(proof, "files.json"), "w", encoding="utf-8"), ensure_ascii=False)
    total = sum(os.path.getsize(os.path.join(proof, f)) for f in files)
    print("비트 %d개 · %d분 %02d초 · 판본 %s · 교정지 파일 %.1fMB" % (len(info), L // 60, L % 60, stamp, total / 1e6))
    print("교정지:", os.path.join(proof, "index.html"))
    print("완성:", final)


if __name__ == "__main__":
    main()
