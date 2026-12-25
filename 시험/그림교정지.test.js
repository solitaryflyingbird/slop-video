// 그림 교정지 화면 시험 — node 시험/그림교정지.test.js <그림 교정지 index.html>
// 비트 띠 → 처음 · 끝 그림, 다시 뽑기 담기 · 고칠 점 · 참조 첨부 · 보내기(asks + redraws 한 번에), 폰 폭.
const path = require("path"), fs = require("fs"), os = require("os");
let puppeteer;
try { puppeteer = require(fs.existsSync(path.join(os.homedir(), "node_modules/puppeteer-core")) ? path.join(os.homedir(), "node_modules/puppeteer-core") : "puppeteer-core"); }
catch (e) { console.log("puppeteer-core 가 없어 건너뜀"); process.exit(0); }
const CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find(fs.existsSync);
if (!CHROME) { console.log("크롬이 없어 건너뜀"); process.exit(0); }
const PAGE = path.resolve(process.argv[2] || "");
if (!fs.existsSync(PAGE)) { console.error("그림 교정지 index.html 경로를 주세요"); process.exit(2); }

let ok = 0, bad = 0;
const check = (name, cond, detail) => { if (cond) ok++; else { bad++; console.log("  ✗", name, detail === undefined ? "" : JSON.stringify(detail)); } };
const wait = ms => new Promise(r => setTimeout(r, ms));
const FAKE = () => {
  const docs = {}, subs = [];
  const snap = col => ({ docs: Object.keys(docs).filter(k => k.startsWith(col + "/")).map(k => ({ id: k.split("/")[1], data: () => docs[k] })) });
  const emit = () => subs.forEach(([col, f]) => f(snap(col)));
  window.__fake = { docs, sent: [], done(col, id, reply) { docs[col + "/" + id] = Object.assign({}, docs[col + "/" + id], { done: true, reply }); emit(); } };
  const db = { collection: col => ({ onSnapshot(f) { subs.push([col, f]); setTimeout(() => f(snap(col)), 0); return () => {}; } }),
               doc: p => ({ set: async o => { docs[p] = o; emit(); } }) };
  const cm = { canSendToClaude: async () => "available", anchorFor: async () => ({ a: 1 }), sendToClaude: async m => { window.__fake.sent.push(m.text); } };
  let n = 0;
  const assets = { upload: async f => { n++; return { id: "a" + n, url: "data:image/gif;base64,R0lGODlhAQABAAAAACw=", sizeBytes: f.size, contentType: f.type }; } };
  window.claude = { use: async x => (x === "db" ? db : x === "comments" ? cm : x === "assets" ? assets : null) };
};

(async () => {
  const b = await puppeteer.launch({ executablePath: CHROME, headless: "new" });
  try {
    const pg = await b.newPage(), errs = [];
    pg.on("pageerror", e => errs.push(String(e)));
    await pg.evaluateOnNewDocument(FAKE);
    await pg.setViewport({ width: 1280, height: 1400 });
    await pg.goto("file://" + PAGE, { waitUntil: "load" });
    await pg.evaluate(() => { try { localStorage.clear(); } catch (e) {} });
    await pg.reload({ waitUntil: "load" });
    await wait(300);
    check("그림 모드", await pg.evaluate(() => document.body.classList.contains("pics")));
    check("영상 숨김", await pg.$eval("#main", e => getComputedStyle(e).display === "none"));
    const B = await pg.evaluate(() => DATA.beats.map(b => b.frames.map(f => f.src)));
    check("첫 비트 처음 그림", (await pg.$eval("#f-a", e => e.getAttribute("src"))) === B[0][0]);
    await pg.click("#chip-b02");
    check("비트 누르면 그 비트 그림", (await pg.$eval("#f-b", e => e.getAttribute("src"))) === B[1][1]);
    const k = await pg.$eval("#r-b", e => e.dataset.k);
    await pg.click("#r-b");
    check("다시 뽑기에 담김", (await pg.$$eval("#rlist .ritem", x => x.length)) === 1 && /담김/.test(await pg.$eval("#r-b", e => e.textContent)));
    await pg.type("#rlist textarea", "얼굴을 설정화처럼");
    const tmp = path.join(os.tmpdir(), "참조시험.png");
    fs.writeFileSync(tmp, Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64"));
    const fi = await pg.$("#rlist input[type=file]");
    await fi.uploadFile(tmp); await wait(300);
    check("참조 첨부", (await pg.$$eval("#rlist .refs img", x => x.length)) === 1);
    check("보낼 것 셈", /다시 뽑기 1장/.test(await pg.$eval("#cnt", e => e.textContent)));
    await pg.type("#memo", "이 비트는 짧게");
    check("수정 요구와 같이 셈", /수정 요구 1비트 · 다시 뽑기 1장/.test(await pg.$eval("#cnt", e => e.textContent)));
    await pg.click("#send"); await wait(400);
    const st = await pg.evaluate(() => ({ docs: window.__fake.docs, sent: window.__fake.sent }));
    const r = st.docs["redraws/" + k];
    check("db 에 다시 뽑기", r && r.key === k && r.memo === "얼굴을 설정화처럼" && r.refs.length === 1 && r.refs[0].id === "a1" && r.done === false, r);
    check("db 에 수정 요구도", st.docs["asks/b02"] && st.docs["asks/b02"].memo === "이 비트는 짧게");
    check("알림 한 번에", st.sent.length === 1 && new RegExp("다시 뽑기 1장: " + k).test(st.sent[0]) && /b02/.test(st.sent[0]), st.sent);
    check("보낸 뒤 기다림 표시", /다시 그리는 중/.test(await pg.$eval("#rlist", e => e.textContent)));
    await pg.evaluate(k => window.__fake.done("redraws", k, "얼굴 다시 그림"), k); await wait(200);
    check("다시 그림 표시", /다시 그림 — 얼굴 다시 그림/.test(await pg.$eval("#rlist", e => e.textContent)));
    await pg.setViewport({ width: 390, height: 844 }); await wait(200);
    check("폰: 가로 넘침 없음", (await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    check("오류 없음", errs.length === 0, errs);
  } finally { await b.close(); }
  console.log("그림 교정지 " + ok + " 통과 · " + bad + " 실패");
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
