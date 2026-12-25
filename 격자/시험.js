// 격자 화면 시험(폰 크기) — node 격자/시험.js <격자/index.html> [스크린숏 앞이름]
const path = require("path"), fs = require("fs"), os = require("os"), http = require("http");
let pp; try { const h = path.join(os.homedir(), "node_modules/puppeteer-core"); pp = require(fs.existsSync(h) ? h : "puppeteer-core"); } catch (e) { console.log("puppeteer-core 가 없어 건너뜀"); process.exit(0); }
const CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find(fs.existsSync);
if (!CHROME) { console.log("크롬이 없어 건너뜀"); process.exit(0); }
let ok = 0, bad = 0; const check = (n, c, d) => { if (c) ok++; else { bad++; console.log("  ✗", n, d === undefined ? "" : JSON.stringify(d)); } }, wait = ms => new Promise(r => setTimeout(r, ms));
const FAKE = () => { const docs = {}, subs = []; const one = p => ({ exists: p in docs, id: p.split("/")[1], data: () => docs[p] }), many = c => ({ docs: Object.keys(docs).filter(k => k.startsWith(c + "/")).map(one) });
  const emit = () => subs.forEach(([k, f]) => f(k.includes("/") ? one(k) : many(k))), sub = k => f => { subs.push([k, f]); setTimeout(() => f(k.includes("/") ? one(k) : many(k)), 0); };
  window.__f = { docs, sent: [] }; const db = { collection: c => ({ onSnapshot: sub(c) }), doc: p => ({ onSnapshot: sub(p), set: async o => { docs[p] = JSON.parse(JSON.stringify(o)); emit(); }, delete: async () => { delete docs[p]; emit(); } }) };
  const cm = { canSendToClaude: async () => "available", anchorFor: async () => ({}), sendToClaude: async m => { window.__f.sent.push(m.text); } }; window.claude = { use: async n => n === "db" ? db : n === "comments" ? cm : null }; };
const T = { html: "text/html", mp4: "video/mp4", jpg: "image/jpeg" };
(async () => {
  const dir = path.dirname(path.resolve(process.argv[2]));
  const sv = http.createServer((q, r) => { const f = path.join(dir, path.basename(decodeURIComponent(q.url.split("?")[0])) || "index.html"); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": T[f.split(".").pop()] || "" });
    if (f.endsWith(".html")) r.write('<!doctype html><meta charset=utf8><meta name=viewport content="width=device-width,initial-scale=1"><style>*{box-sizing:border-box}body{margin:0}[hidden]{display:none!important}</style>'); r.end(fs.readFileSync(f)); }).listen(0);
  const b = await pp.launch({ executablePath: CHROME, headless: "new", args: ["--autoplay-policy=no-user-gesture-required"] });
  try {
    const g = await b.newPage(), errs = []; g.on("pageerror", e => errs.push(String(e))); await g.evaluateOnNewDocument(FAKE);
    await g.setViewport({ width: 390, height: 640, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
    await g.goto("http://localhost:" + sv.address().port + "/index.html", { waitUntil: "load" }); await wait(900);
    const S = () => g.evaluate(() => ({ pi, id: V(pi).id, loop, paused, busy, clk, on: document.querySelectorAll("#mv .on").length, k: cur && cur.k }));
    const box = await g.$eval("#stage", e => { const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
    const swipe = async (dx, dy) => { await g.touchscreen.touchStart(box.x, box.y); for (let i = 1; i <= 5; i++) await g.touchscreen.touchMove(box.x + dx * i / 5, box.y + dy * i / 5); await g.touchscreen.touchEnd(); await wait(700); };
    let s = await S(); check("켜면 첫 비트가 바로 재생", s.pi === 0 && !s.paused && s.clk > .1 && s.on === 1, s);
    const fit = await g.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, h: document.documentElement.scrollHeight - innerHeight, go: document.getElementById("go").getBoundingClientRect().bottom, vh: innerHeight, small: [...document.querySelectorAll(".ctl button")].filter(b => b.getBoundingClientRect().height < 44 || b.scrollWidth > b.clientWidth + 1).map(b => b.textContent) }));
    check("한 화면에 다 들어감(가로 · 세로)", fit.over <= 0 && fit.h <= 0 && fit.go <= fit.vh, fit); check("버튼은 엄지 크기 · 글자 안 잘림", !fit.small.length, fit.small);
    const many = await g.evaluate(() => P.findIndex(p => p["안"].length > 1));
    await swipe(0, -90); check("위로 밀면 다음 비트", (await S()).pi === 1, await S()); await swipe(0, 90); check("아래로 밀면 앞 비트", (await S()).pi === 0, await S());
    await g.evaluate(i => enter(i), many); await wait(600); const a = (await S()).id; await swipe(-110, 0); s = await S();
    check("옆으로 밀면 같은 비트의 다른 안 · 전체 재생은 그대로", s.pi === many && s.id !== a && !s.loop, s); await g.evaluate(() => { loop = true; }); check("고른 길이 저장됨", await g.evaluate(id => Object.values(__f.docs["pick/now"].pick).includes(id), s.id));
    await swipe(110, 0); check("되밀면 돌아옴", (await S()).id === a, await S());
    await g.touchscreen.tap(box.x, box.y); await wait(200); const p1 = await S(); await wait(300); const p2 = await S(); check("톡 치면 멈춤", p1.paused && Math.abs(p2.clk - p1.clk) < .02, [p1, p2]); await g.touchscreen.tap(box.x, box.y); await wait(400); const p3 = await S(); check("다시 톡 치면 이어서", !p3.paused && Math.abs(p3.clk - p2.clk) > .02, [p2, p3]);   // 짧은 안은 되풀이로 처음에 돌아가 있을 수 있다
    const vids = await g.evaluate(() => Object.values(VA).filter(x => x.v.clips[0].k === "v").map(x => x.v.id)), dead = [];
    for (const id of vids) { await g.evaluate(i => choose(i), id); let r; for (let i = 0; i < 25; i++) { await wait(120); r = await S(); if (!r.busy && r.clk > .15) break; } if (r.busy || r.k !== "v" || r.clk < .1 || r.on !== 1) dead.push([id, r]); } check("영상 안이 모두 재생됨(" + vids.length + ")", !dead.length, dead);
    await g.tap("#fold"); await wait(300); const f = await g.evaluate(() => Object.keys(S.fold)); check("접으면 표시되고 다른 안으로", f.length === 1 && (await S()).id !== f[0], f);
    await g.evaluate(() => { const l = live(P[pi]); S.link[V(pi - 1).id + "~" + l[0].id] = "bad"; }); const mix = await g.evaluate(() => { const i = P.findIndex(p => p["안"].some(v => S.fold[v.id])); let n = 0; for (let t = 0; t < 300; t++) if (S.fold[mix()[P[i].id]]) n++; return n; }); check("아무 길은 접은 안을 안 씀", mix === 0, mix);
    await g.evaluate(() => { S.link = {}; }); await g.tap("#paths"); await wait(100); await g.tap("#rnd"); await wait(700); s = await S(); check("아무 길이나 → 안이 갈리는 첫 비트부터 이어서", s.pi === many && !s.loop && !s.paused, s);
    await g.evaluate(() => enter(1)); await wait(200); await g.tap("#paths"); await wait(100); await g.tap("#link"); await wait(80); await g.tap("#spx"); check("앞 이음 표시", await g.evaluate(() => Object.entries(__f.docs).some(([k, v]) => k.startsWith("links/") && v.v === "good")));
    await g.tap("#paths"); await wait(100); await g.tap("#sps"); await wait(100); check("길 저장", await g.evaluate(() => Object.keys(__f.docs).filter(k => k.startsWith("paths/")).length === 1 && document.querySelectorAll("#pl>div").length === 1)); await g.tap("#spx");
    const asks = () => g.evaluate(() => Object.keys(__f.docs).filter(k => k.startsWith("asks/")).map(k => __f.docs[k])), vid = await g.evaluate(l => l.filter(id => P[VA[id].i]["안"].filter(v => v.clips[0].k === "v").length > 1).pop(), vids);      // 조합할 짝이 있는 비트에서
    await g.evaluate(id => { Object.keys(__f.docs).filter(k => k.startsWith("folds/")).forEach(k => delete __f.docs[k]); S.fold = {}; choose(id); }, vid); await wait(500); await g.tap("#go"); await wait(100); check("딸깍은 크레딧을 먼저 보여 줌 · 아직 안 보냄", (await asks()).length === 0 && /2개.*160크레딧/.test(await g.$eval("#sas", e => e.textContent)));
    await g.select("#n", "1"); await g.type("#memo", "더 크게"); await g.tap("#sas"); await wait(150); await g.evaluate(() => document.getElementById("sas").click()); await wait(100); let q = await asks(); check("딸깍 보내기 · 두 번 눌러도 한 번만", q.length === 1 && q[0].kind === "애니메" && q[0].n === 1 && q[0].credit === 80 && q[0].from === vid && q[0].memo === "더 크게", q); await g.tap("#sax");
    await g.evaluate(() => document.querySelector("#vs .add").click()); await wait(80); await g.tap("#sas"); await wait(150); q = await asks(); check("사진 더 뽑기", q.length === 2 && q.some(x => x.kind === "사진" && x.n === 4 && !x.credit), q); await g.tap("#sax");
    await g.tap("#mixb"); await wait(100); const dis = await g.$eval("#sas", e => e.disabled); await g.evaluate(() => document.querySelector("#two button").click()); await g.tap("#sas"); await wait(150); q = (await asks()).find(x => x.kind === "조합"); check("조합: 둘을 골라야 보냄", dis && q && q.from === vid && q.with && q.with !== vid && !q.credit, q); await g.tap("#sax");
    // 콘티 누르기 · 확정
    await g.evaluate(i => { S.fold = {}; loop = true; choose(P[i]["안"][0].id); }, many); await wait(400); const hd = async i => { await g.evaluate(k => document.querySelectorAll("#gh button")[k].click(), i); await wait(700); };
    await hd(many); s = await S(); const an = s.id; check("콘티를 누르면 애니메가 나옴", s.pi === many && !/-1$/.test(an), s); await hd(many); check("한 번 더 누르면 콘티로", /-1$/.test((await S()).id)); await hd(many);
    const cnt = () => g.evaluate(i => ({ hit: [...document.querySelectorAll("#g .hit")].filter(h => VA[h.dataset.v].i === i).length, cards: document.querySelectorAll("#vs button").length, txt: document.querySelector("#vs b").textContent, h: document.querySelectorAll("#gh button")[i].textContent }), many), c0 = await cnt();
    await g.tap("#fix"); await wait(200); const c1 = await cnt(); check("확정하면 그것만 번호 없이", c0.hit > 0 && c1.hit === 0 && c1.cards === 1 && !/^\d+ /.test(c1.txt) && c1.h === "확정" && await g.$eval("#go", e => e.disabled), [c0, c1]); check("확정이 저장됨", await g.evaluate((i, id) => __f.docs["fix/" + P[i].id].v === id, many, an));
    await swipe(-110, 0); check("확정한 비트는 밀어도 그대로", (await S()).id === an); check("아무 길도 확정은 안 바꿈", await g.evaluate((i, id) => { for (let t = 0; t < 100; t++) if (mix()[P[i].id] !== id) return false; return true; }, many, an));
    await g.tap("#fix"); await wait(200); check("확정 풀기", (await cnt()).hit === c0.hit && (await S()).id === an);
    // 칸을 누르면 거기서부터: 재생 방식은 버튼으로만 바뀐다
    const hit = async () => { await g.evaluate(i => { const h = [...document.querySelectorAll("#g .hit")].find(x => VA[x.dataset.v].i === i); h.dispatchEvent(new MouseEvent("click", { bubbles: true })); }, many); await wait(300); };
    await g.evaluate(() => { loop = false; }); await hit(); s = await S(); check("전체 재생 중 번호를 누르면 거기서부터 전체로", s.pi === many && !s.loop && !s.paused, s);
    await g.evaluate(() => enter(0)); await wait(300); await hd(many); const h1 = await S(); await hd(many); s = await S(); check("전체 재생 중 칸을 누르면 거기서부터 · 고른 안 그대로", h1.pi === many && !h1.loop && s.id === h1.id && !s.loop, [h1, s]);
    await g.evaluate(() => { loop = true; }); await hit(); check("이 비트만 볼 때 누르면 그대로 이 비트만", (await S()).loop && (await S()).pi === many);
    await g.evaluate(i => choose(P[i]["안"][1].id), many); await wait(300); const lb = await g.$eval("#loop", e => e.textContent); await g.tap("#loop"); await wait(500); s = await S(); check("부분 → 전체 재생: 처음부터 이어서", lb === "전체 재생" && s.pi === 0 && !s.loop && !s.paused, [lb, s]);
    await g.tap("#loop"); await wait(150); check("전체 → 이 비트만", (await S()).loop); await g.tap("#loop"); await wait(200); check("다시 전체로", !(await S()).loop && (await S()).pi === 0);
    // 컷별 속도: 그 안에만, 바로 바뀌고 저장된다
    await g.evaluate(id => { loop = true; choose(id); }, vid); await wait(500); await g.tap("#sv"); await wait(150); const sz = await g.evaluate(() => [...document.querySelectorAll("#ss button")].filter(b => b.getBoundingClientRect().height < 44 || b.scrollWidth > b.clientWidth + 1).length), l1 = await g.evaluate(() => dur(V(pi)));
    await g.tap("#ss button:last-child"); await wait(700); const q1 = await g.evaluate(() => ({ rate: W[vo].playbackRate, d: dur(V(pi)), t: document.getElementById("sv").textContent, id: V(pi).id, paused, oth: P.flatMap(p => p["안"]).filter(v => sp(v) !== 1).length, doc: __f.docs["speed/" + V(pi).id] }));
    check("컷 속도 2배 · 그 컷에만 · 저장", !sz && q1.rate === 2 && Math.abs(q1.d * 2 - l1) < .01 && q1.t === "2배" && q1.id === vid && !q1.paused && q1.oth === 1 && q1.doc.v === 2, [sz, l1, q1]);
    const pic = await g.evaluate(() => { const x = Object.values(VA).filter(x => x.v.clips[0].k === "i" && !fixed(P[x.i])).sort((a, b) => b.v.clips[0].sec - a.v.clips[0].sec)[0]; choose(x.v.id); return x.v.id; }); await wait(500); const r1 = await g.evaluate(() => sp(V(pi))); await g.tap("#ss button:first-child"); await wait(250); const c3 = await S(), t3 = Date.now(); await wait(400); const c4 = await S(), rt = (c4.clk - c3.clk) / ((Date.now() - t3) / 1000); check("그림 컷도 0.5배로 느리게", r1 === 1 && c4.id === pic && rt > .3 && rt < .7, [r1, rt]);
    await g.tap("#ss button:nth-child(3)"); await wait(200); check("1배로 되돌리기", await g.evaluate(() => sp(V(pi)) === 1 && document.getElementById("sv").className === "")); await g.tap("#sv"); await wait(100); check("속도 단추 접기", await g.$eval("#ss", e => e.hidden));
    // 이어 재생: 두 비트 넘어가는 동안 화면이 비지 않는가
    await g.evaluate(i => { loop = false; paused = false; enter(i); window.__gap = 0; const f = () => { if (document.querySelectorAll("#mv .on").length !== 1) __gap++; requestAnimationFrame(f); }; setTimeout(f, 400); }, Math.max(0, many - 1)); const p0 = (await S()).pi; for (let i = 0; i < 40 && (await S()).pi < p0 + 1; i++) await wait(400); await wait(500);
    check("저절로 다음 비트로", (await S()).pi > p0, await S()); check("넘어갈 때 화면이 비지 않음", await g.evaluate(() => __gap) === 0);
    if (process.argv[3]) { const v = await g.evaluate(() => P.reduce((m, p, i) => p["안"].length > P[m]["안"].length ? i : m, 0)); await g.evaluate(i => { Object.keys(__f.docs).filter(k => /^(folds|links)/.test(k)).forEach(k => delete __f.docs[k]); __f.docs["fix/" + P[i].id] = { v: P[i]["안"][1].id }; choose(P[i]["안"][1].id); }, v); await wait(2600); await g.screenshot({ path: process.argv[3] + ".png" });
      await g.setViewport({ width: 844, height: 390, deviceScaleFactor: 1, hasTouch: true, isMobile: true }); await wait(400); check("눕혀도 넘치지 않음", await g.evaluate(() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight + 1), await g.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight])); await g.screenshot({ path: process.argv[3] + "_눕힘.png" }); }
    check("오류 없음", !errs.length, errs);
  } finally { await b.close(); sv.close(); }
  console.log("격자 화면: " + ok + " 통과 · " + bad + " 실패"); process.exit(bad ? 1 : 0);
})();
