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
  const docs = {}, subs = [];            // docs: "asks/b02" → 값
  const snap = col => ({ docs: Object.keys(docs).filter(k => k.startsWith(col + "/")).map(k => ({ id: k.split("/")[1], data: () => docs[k] })) });
  const emit = () => subs.forEach(([col, f]) => f(snap(col)));
  window.__fake = { docs, sent: [], done(id, reply) { docs["asks/" + id] = Object.assign({}, docs["asks/" + id], { done: true, reply }); emit(); } };
  const db = {
    collection: col => ({ onSnapshot(f) { subs.push([col, f]); setTimeout(() => f(snap(col)), 0); return () => {}; } }),
    doc: p => ({ set: async o => { docs[p] = o; emit(); } }),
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
    const n = await pg.$$eval("#beats button", x => x.length);
    check("비트 띠", n >= 2, n);
    check("제목", (await pg.$eval("#ttl", e => e.textContent)).length > 0);
    check("밖에서는 보내기 꺼짐", await pg.$eval("#send", e => e.disabled));
    check("밖이라는 알림", /쓸 수 없는 보기/.test(await pg.$eval("#toast", e => e.textContent)));
    check("영상은 통째 하나", (await pg.$eval("#main", e => e.getAttribute("src"))) === "full.mp4");
    check("비트 카드 목록 없음", (await pg.$$eval(".beat", x => x.length)) === 0);
    await pg.waitForFunction(() => document.getElementById("main").readyState >= 1, { timeout: 5000 }).catch(() => {});
    const st2 = await pg.evaluate(() => DATA.beats[1].start);
    await pg.click("#chip-b02");
    await wait(500);
    const t2 = await pg.$eval("#main", e => e.currentTime);
    check("비트 누르면 그 시각으로", t2 >= st2 - 0.05 && t2 < st2 + 1.5, [t2, st2]);
    check("영상은 그대로(갈아 끼우지 않음)", (await pg.$eval("#main", e => e.getAttribute("src"))) === "full.mp4");
    check("누른 비트 표시", await pg.$eval("#chip-b02", e => e.classList.contains("on")));
    check("고른 비트 칸", (await pg.$eval("#eid", e => e.textContent)) === "02" && (await pg.$eval("#memo", e => e.dataset.beat)) === "b02");
    await pg.keyboard.press("]");
    await wait(400);
    check("] 다음 비트", (await pg.$eval("#memo", e => e.dataset.beat)) === "b03" && (await pg.$eval("#main", e => e.currentTime)) >= (await pg.evaluate(() => DATA.beats[2].start)) - 0.05);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.click("#chip-b01"); await wait(200);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.type("#memo", "그림을 바꿔 줘");
    check("쓰면 보낼 수 셈", /1비트/.test(await pg.$eval("#cnt", e => e.textContent)));
    check("띠에 초안 표시", (await pg.$eval("#chip-b01", e => e.dataset.s)) === "draft");
    await pg.reload({ waitUntil: "load" });
    await wait(300);
    check("초안은 브라우저에 남음", (await pg.$eval("#memo", e => e.value)) === "그림을 바꿔 줘");
    await pg.click("#all");
    await wait(400);
    check("처음부터는 0초 근처", (await pg.$eval("#main", e => e.currentTime)) < 1.5);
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
    await pg.click("#chip-b02"); await wait(200);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.type("#memo", "자막을 짧게");
    await pg.click("#send");
    await wait(400);
    const st = await pg.evaluate(() => ({ docs: window.__fake.docs, sent: window.__fake.sent }));
    check("db 에 비트 문서", st.docs["asks/b02"] && st.docs["asks/b02"].memo === "자막을 짧게" && st.docs["asks/b02"].done === false && st.docs["asks/b02"].stamp, st.docs);
    check("댓글 알림", st.sent.length === 1 && st.sent[0].startsWith("[비디오 보내기]") && /b02/.test(st.sent[0]), st.sent);
    check("보낸 뒤 기다림 표시", /기다리는/.test(await pg.$eval("#st", e => e.textContent)) && (await pg.$eval("#chip-b02", e => e.dataset.s)) === "wait");
    check("보낸 것은 다시 세지 않음", /없음/.test(await pg.$eval("#cnt", e => e.textContent)));
    await pg.evaluate(() => window.__fake.done("b02", "자막을 두 줄로 줄였어요"));
    await wait(200);
    check("반영됨 표시", /반영됨 — 자막을 두 줄로/.test(await pg.$eval("#st", e => e.textContent)) && (await pg.$eval("#chip-b02", e => e.dataset.s)) === "done");
    check("반영되면 칸 비움", (await pg.$eval("#memo", e => e.value)) === "");
    // 조절: 앞 · 뒤 자르기, 속도, 끝 멈춤 → db edits, 띠 표시, 재생이 따름
    await pg.click("#chip-b01"); await wait(200);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.evaluate(() => { document.getElementById("adj").open = true; });
    const setR = (id, val) => pg.evaluate((id, val) => { const r = document.getElementById(id); r.value = val; r.dispatchEvent(new Event("input", { bubbles: true })); }, id, val);
    const d1 = await pg.evaluate(() => DATA.beats[0].dur);
    await setR("a-out", 1); await setR("a-speed", 0.5);
    await wait(800);
    const ed = await pg.evaluate(() => window.__fake.docs["edits/b01"]);
    check("조절 값이 db 에", ed && ed.out === 1 && ed.speed === 0.5 && ed.in === 0 && ed.hold === 0 && ed.stamp, ed);
    check("조절한 길이 계산", (await pg.$eval("#o-new", e => e.textContent)) === ((d1 - 1) / 0.5).toFixed(1) + "초");
    check("띠에 조절 표시", await pg.$eval("#chip-b01", e => e.classList.contains("ed")));
    const s2 = await pg.evaluate(() => DATA.beats[1].start);
    await pg.evaluate(t => { const v = document.getElementById("main"); v.currentTime = t; v.play(); }, s2 - 1.3);
    await wait(250);
    check("속도가 비트를 따름", Math.abs((await pg.$eval("#main", e => e.playbackRate)) - 0.5) < 0.01);
    await wait(700);
    const tj = await pg.$eval("#main", e => e.currentTime);
    check("뒤 자른 곳은 건너뜀", tj >= s2 - 0.05, [tj, s2]);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.click("#chip-b01"); await wait(150);
    await pg.click("#a-reset"); await wait(800);
    const ed2 = await pg.evaluate(() => window.__fake.docs["edits/b01"]);
    check("되돌리기", ed2 && ed2.out === 0 && ed2.speed === 1 && !(await pg.$eval("#chip-b01", e => e.classList.contains("ed"))), ed2);
    // 구간 속도: 비트 안 몇 초~몇 초를 n배
    await pg.click("#chip-b02"); await wait(150);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.evaluate(() => { document.getElementById("adj").open = true; });
    await pg.click("#a-addseg"); await wait(100);
    check("구간 줄이 생김", (await pg.$$eval("#segs .seg", x => x.length)) === 1);
    await setR("sr-a0", 0); await setR("sr-b0", 1); await setR("sr-speed0", 0.5);
    await wait(800);
    const sg = await pg.evaluate(() => window.__fake.docs["edits/b02"]);
    check("구간 속도가 db 에", sg && sg.segs && sg.segs.length === 1 && sg.segs[0].a === 0 && sg.segs[0].b === 1 && sg.segs[0].speed === 0.5, sg);
    const d2 = await pg.evaluate(() => DATA.beats[1].dur);
    check("구간 속도 길이 계산", (await pg.$eval("#o-new", e => e.textContent)) === (d2 + 1).toFixed(1) + "초");
    const s2b = await pg.evaluate(() => DATA.beats[1].start);
    await pg.evaluate(t => { const v = document.getElementById("main"); v.currentTime = t; v.play(); }, s2b + 0.2);
    await wait(250);
    check("구간 안에서는 그 배속", Math.abs((await pg.$eval("#main", e => e.playbackRate)) - 0.5) < 0.01);
    await pg.evaluate(() => document.getElementById("main").pause());
    await pg.click("#chip-b02"); await wait(150);
    await pg.$$eval("#segs .seg .sh button", x => x[0].click()); await wait(800);
    const sg2 = await pg.evaluate(() => window.__fake.docs["edits/b02"]);
    check("구간 빼기", sg2 && sg2.segs.length === 0, sg2);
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
