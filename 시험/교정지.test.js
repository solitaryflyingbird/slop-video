// 교정지 화면 시험 — node 시험/교정지.test.js <교정지/index.html>
// 1) 아티팩트 밖(읽기 전용)  2) 가짜 db · 댓글을 심은 보기  3) 폰 폭. puppeteer-core · 크롬.
const path = require("path"), fs = require("fs"), os = require("os");
let puppeteer;
try { puppeteer = require(fs.existsSync(path.join(os.homedir(), "node_modules/puppeteer-core")) ? path.join(os.homedir(), "node_modules/puppeteer-core") : "puppeteer-core"); }
catch (e) { console.log("puppeteer-core 가 없어 건너뜀"); process.exit(0); }
const CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find(fs.existsSync);
if (!CHROME) { console.log("크롬이 없어 건너뜀"); process.exit(0); }
const PAGE = path.resolve(process.argv[2] || "");
if (!fs.existsSync(PAGE)) { console.error("교정지 index.html 경로를 주세요"); process.exit(2); }
const URL_ = "file://" + PAGE;

let ok = 0, bad = 0;
const check = (name, cond, detail) => { if (cond) ok++; else { bad++; console.log("  ✗", name, detail === undefined ? "" : JSON.stringify(detail)); } };
const wait = ms => new Promise(r => setTimeout(r, ms));

// 가짜 런타임: db 는 메모리, 댓글은 보낸 글을 모은다. 시험이 window.__fake 로 들여다본다.
const FAKE = () => {
  const docs = {}, subs = [];
  const snap = () => ({ docs: Object.keys(docs).map(id => ({ id, data: () => docs[id] })) });
  const emit = () => subs.forEach(f => f(snap()));
  window.__fake = { docs, sent: [], done(id, reply) { docs[id] = Object.assign({}, docs[id], { done: true, reply }); emit(); } };
  const db = {
    collection: () => ({ onSnapshot(f) { subs.push(f); setTimeout(() => f(snap()), 0); return () => {}; } }),
    doc: p => ({ set: async o => { docs[p.split("/")[1]] = o; emit(); } }),
  };
  const cm = { canSendToClaude: async () => "available", anchorFor: async () => ({ a: 1 }),
               sendToClaude: async m => { window.__fake.sent.push(m.text); } };
  window.claude = { use: async n => (n === "db" ? db : n === "comments" ? cm : null) };
};

(async () => {
  const b = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--autoplay-policy=no-user-gesture-required"] });
  try {
    // ── 1. 아티팩트 밖 ──
    let pg = await b.newPage(), errs = [];
    pg.on("pageerror", e => errs.push(String(e)));
    await pg.setViewport({ width: 1280, height: 900 });
    await pg.goto(URL_, { waitUntil: "load" });
    await wait(300);
    const n = await pg.$$eval(".beat", x => x.length);
    check("비트 칸", n >= 2, n);
    check("제목", (await pg.$eval("#ttl", e => e.textContent)).length > 0);
    check("밖에서는 보내기 꺼짐", await pg.$eval("#send", e => e.disabled));
    check("밖이라는 알림", /쓸 수 없는 보기/.test(await pg.$eval("#toast", e => e.textContent)));
    await pg.click("#beat-b02 .play");
    await wait(400);
    check("비트 누르면 그 클립", (await pg.$eval("#main", e => e.getAttribute("src"))) === "b02.mp4");
    check("누른 비트 표시", await pg.$eval("#beat-b02", e => e.classList.contains("on")));
    check("자막 띠", (await pg.$$eval("#strip button", x => x.length)) > 0);
    await pg.keyboard.press("]");
    await wait(300);
    check("] 다음 비트", (await pg.$eval("#main", e => e.getAttribute("src"))) === "b03.mp4");
    await pg.type("#memo-b01", "그림을 바꿔 줘");
    check("쓰면 보낼 수 셈", /1비트/.test(await pg.$eval("#cnt", e => e.textContent)));
    await pg.reload({ waitUntil: "load" });
    await wait(300);
    check("초안은 브라우저에 남음", (await pg.$eval("#memo-b01", e => e.value)) === "그림을 바꿔 줘");
    await pg.click("#all");
    await wait(400);
    check("통째 재생은 첫 비트부터", (await pg.$eval("#main", e => e.getAttribute("src"))) === "b01.mp4" && /통째/.test(await pg.$eval("#now", e => e.textContent)));
    check("오류 없음(밖)", errs.length === 0, errs);
    await pg.close();

    // ── 2. 가짜 db · 댓글 ──
    pg = await b.newPage(); errs = [];
    pg.on("pageerror", e => errs.push(String(e)));
    await pg.evaluateOnNewDocument(FAKE);
    await pg.setViewport({ width: 1280, height: 900 });
    await pg.goto(URL_, { waitUntil: "load" });
    await pg.evaluate(() => { try { localStorage.clear(); } catch (e) {} });
    await pg.reload({ waitUntil: "load" });
    await wait(300);
    check("안에서는 보내기 켜짐", !(await pg.$eval("#send", e => e.disabled)));
    await pg.type("#memo-b02", "자막을 짧게");
    await pg.click("#send");
    await wait(400);
    const st = await pg.evaluate(() => ({ docs: window.__fake.docs, sent: window.__fake.sent }));
    check("db 에 비트 문서", st.docs.b02 && st.docs.b02.memo === "자막을 짧게" && st.docs.b02.done === false && st.docs.b02.stamp, st.docs);
    check("댓글 알림", st.sent.length === 1 && st.sent[0].startsWith("[비디오 보내기]") && /b02/.test(st.sent[0]), st.sent);
    check("보낸 뒤 기다림 표시", /기다리는/.test(await pg.$eval("#st-b02", e => e.textContent)));
    check("보낸 것은 다시 세지 않음", /없음/.test(await pg.$eval("#cnt", e => e.textContent)));
    await pg.evaluate(() => window.__fake.done("b02", "자막을 두 줄로 줄였어요"));
    await wait(200);
    check("반영됨 표시", /반영됨 — 자막을 두 줄로/.test(await pg.$eval("#st-b02", e => e.textContent)));
    check("반영되면 칸 비움", (await pg.$eval("#memo-b02", e => e.value)) === "");
    check("오류 없음(안)", errs.length === 0, errs);

    // ── 3. 폰 폭 ──
    await pg.setViewport({ width: 400, height: 860 });   // 발행 때 viewport meta 가 붙으므로 여기선 폭만
    await wait(300);
    const ov = await pg.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check("폰: 가로 넘침 없음", ov <= 0, ov);
    const bar = await pg.$eval(".bar", e => e.getBoundingClientRect().bottom);
    check("폰: 보내기 띠는 바닥", Math.abs(bar - 860) < 2, bar);
    await pg.close();
  } finally { await b.close(); }
  console.log("교정지 " + ok + " 통과 · " + bad + " 실패");
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
