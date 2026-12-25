// 콘티 화면 시험 — node 시험/콘티.test.js <콘티 교정지/index.html> [스크린숏.png]
const path = require("path"), fs = require("fs"), os = require("os");
let pp; try { const h = path.join(os.homedir(), "node_modules/puppeteer-core"); pp = require(fs.existsSync(h) ? h : "puppeteer-core"); } catch (e) { console.log("puppeteer-core 가 없어 건너뜀"); process.exit(0); }
const CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find(fs.existsSync);
if (!CHROME) { console.log("크롬이 없어 건너뜀"); process.exit(0); }
let ok = 0, bad = 0; const check = (n, c, d) => { if (c) ok++; else { bad++; console.log("  ✗", n, d === undefined ? "" : JSON.stringify(d)); } }, wait = ms => new Promise(r => setTimeout(r, ms));
const FAKE = () => { const docs = {}, subs = []; const snap = c => ({ docs: Object.keys(docs).filter(k => k.startsWith(c + "/")).map(k => ({ id: k.split("/")[1], data: () => docs[k] })) }), emit = () => subs.forEach(([c, f]) => f(snap(c)));
  window.__f = { docs, sent: [], emit }; const db = { collection: c => ({ onSnapshot(f) { subs.push([c, f]); setTimeout(() => f(snap(c)), 0); } }), doc: p => ({ set: async o => { docs[p] = o; emit(); } }) };
  const cm = { canSendToClaude: async () => "available", anchorFor: async () => ({}), sendToClaude: async m => { window.__f.sent.push(m.text); } }; window.claude = { use: async n => n === "db" ? db : n === "comments" ? cm : null }; };
(async () => {
  const b = await pp.launch({ executablePath: CHROME, headless: "new" });
  try {
    const g = await b.newPage(), errs = []; g.on("pageerror", e => errs.push(String(e))); await g.evaluateOnNewDocument(FAKE);
    await g.setViewport({ width: 390, height: 844, deviceScaleFactor: 2 });
    const url = "file://" + path.resolve(process.argv[2]); await g.goto(url, { waitUntil: "load" }); await g.evaluate(() => localStorage.clear()); await g.reload({ waitUntil: "load" }); await wait(400);
    const T = (s, f, ...a) => g.$eval(s, f, ...a), txt = s => T(s, e => e.textContent);
    const info = await g.evaluate(() => { const s = DATA.cuts.find(c => c.cuts.length), p = DATA.cuts.find(c => !c.cuts.length); return { n: DATA.cuts.length, leaves: leaves().length, s: s.id, k: s.cuts[0].id, kn: s.cuts.length, p: p.id, psec: p.sec }; });
    check("한눈에: 큰 컷만 4칸", await g.evaluate(() => document.body.classList.contains("glance") && getComputedStyle(document.querySelector(".wall")).gridTemplateColumns.split(" ").length === 4 && [...document.querySelectorAll(".kids")].every(k => getComputedStyle(k).display === "none")));
    check("큰 컷 수", await g.$$eval(".big", x => x.length) === info.n);
    check("제목", (await txt("#ttl")).length > 0); check("처음엔 고른 컷 칸이 닫힘", await T("#edit", e => e.hidden));
    check("화면에 그림", await T("#stage img.on", e => e.complete && e.naturalWidth > 0));
    if (process.argv[3]) await g.screenshot({ path: process.argv[3], fullPage: true });
    const click = s => T(s, e => e.click());
    await click("#vd"); check("자세히: 작은 컷이 보임", await T("#c-" + CSSesc(info.k), e => e.offsetWidth > 0));
    await click("#c-" + CSSesc(info.s)); check("나뉜 컷은 길이를 작은 컷에서", await T("#sec", e => e.disabled) && (await txt("#ei")).includes(info.kn + "개"));
    await click("#c-" + CSSesc(info.k)); check("작은 컷은 더 안 나눔", await T("#lsplit", e => e.hidden));
    await click("#c-" + CSSesc(info.p)); check("누른 막 아래에 칸이 열림", await T("#edit", (e, k) => !e.hidden && e.parentElement.contains(document.getElementById("c-" + k)), info.p));
    await g.evaluate(() => { const s = document.getElementById("sec"); s.value = .5; s.dispatchEvent(new Event("input")); });
    check("길이가 바로 반영", (await txt("#osec")) === "0.5초");
    const seen = await g.evaluate(async id => { play(id); const q = leaves(), i = q.findIndex(c => c.id === id), t0 = performance.now(); while (performance.now() - t0 < 3000) { const n = [...document.querySelectorAll(".c.now")].map(e => e.id.slice(2)); if (i + 1 < q.length ? n.includes(q[i + 1].id) : !n.length && performance.now() - t0 > 300) return Math.round(performance.now() - t0); await new Promise(r => requestAnimationFrame(r)); } return -1; }, info.p);
    check("바꾼 길이로 재생", seen > 400 && seen < 1100, seen);
    await click("#play"); check("멈춤", (await txt("#play")).startsWith("▶"));
    const last = await g.evaluate(() => BIG[BIG.length - 1]);
    await g.select("#to", last); check("영역을 고르면 4컷이 기본", await T("#split", e => e.value) === "4"); await g.select("#split", "3");
    check("영역이 벽에 표시됨", await g.$$eval(".c.area", x => x.length) === await g.evaluate(k => BIG.length - BIG.indexOf(k), info.p)); await click("#redraw"); await g.type("#memo", "손만 보이게");
    check("보낼 것 셈", (await txt("#cnt")).includes("1개"), await txt("#cnt"));
    await g.reload({ waitUntil: "load" }); await wait(300); check("초안이 남음", await T("#memo", e => e.value) === "손만 보이게" || (await txt("#cnt")).includes("1개"));
    await click("#send"); await wait(400);
    const r = await g.evaluate(() => window.__f), d = r.docs["conti/" + info.p];
    check("db 에 요구", d && d.memo === "손만 보이게" && d.split === 3 && d.to === last && d.redraw === true && d.sec === .5 && d.done === false && !!d.stamp, d);
    check("알림 한 번", r.sent.length === 1 && r.sent[0].startsWith("[콘티 보내기]") && r.sent[0].includes(info.p + "~" + last + "→3컷"), r.sent);
    await g.evaluate(k => { window.__f.docs["conti/" + k].done = true; window.__f.docs["conti/" + k].reply = "나눴어요"; window.__f.emit(); }, info.p); if (await T("#edit", e => e.hidden)) await click("#c-" + CSSesc(info.p));
    check("반영됨 표시", (await txt("#st")) === "반영됨 — 나눴어요");
    check("폰: 가로 넘침 없음", await g.evaluate(() => document.documentElement.scrollWidth <= innerWidth)); check("오류 없음", !errs.length, errs);
  } finally { await b.close(); }
  console.log("콘티 화면 " + ok + " 통과 · " + bad + " 실패"); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
function CSSesc(s) { return s.replace(/[^\w-]/g, "\\$&"); }
