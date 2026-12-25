/* 휴대폰 손동작 점검: 뒤로 가기 버튼, 좌우로 밀기, 달력 칸 누르기, 홈 화면 바로가기, 창 끌어내려 닫기, 글자 크기, 지우기 확인, 닫기 전 묻기, 메뉴에서 탭 옮기기, 평일·공휴일 달력이 그대로 되는지 확인합니다.
   준비: npm i -D playwright && npx playwright install chromium
   실행: python -m http.server 8000  (다른 창에서)  →  node tests/mobile-check.mjs http://127.0.0.1:8000
   결과: 항목마다 OK/FAIL, 하나라도 FAIL이면 끝날 때 종료 코드 1 */
import { chromium as pw } from 'playwright';
const base = process.argv[2] || 'http://127.0.0.1:8000';
const browser = await pw.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
const results = [];
const check = (name, ok, info) => { results.push(ok); console.log((ok ? 'OK   ' : 'FAIL ') + name + (ok ? '' : '  ' + JSON.stringify(info))); };
async function phone(hash, when) {
  const ctx = await browser.newContext({ viewport:{width:390,height:844}, isMobile:true, hasTouch:true, locale:'ko-KR', timezoneId:'Asia/Seoul' });
  await ctx.route(u => !u.toString().startsWith(base), r => r.abort());   // 날씨·공휴일 같은 바깥 주소는 막고 앱만 시험
  const page = await ctx.newPage(); const errs = []; page.on('pageerror', e => errs.push(e.message));
  if (when) await page.clock.install({ time: new Date(when) });   // 오늘 날짜를 정해 놓고 시험
  await page.goto(base + '/index.html#' + hash, { waitUntil:'domcontentloaded' }); await page.waitForTimeout(700);
  return { ctx, page, errs };
}
const run = async (n, fn) => { try { await fn(); } catch(e) { check(n + '번 시험이 중간에 멈춤', false, String(e.message).split('\n')[0]); } };
const openIds = page => page.evaluate(() => [...document.querySelectorAll('dialog[open]')].map(d => d.id));
const back = async page => { await page.goBack().catch(() => {}); await page.waitForTimeout(300); };

await run('1', async () => { // 1. 뒤로 가기: 창이 열려 있으면 맨 위 창만 닫히고 앱 화면은 그대로
  const { ctx, page, errs } = await phone('home');
  await page.tap('.fab'); await page.waitForTimeout(300);
  const a = await openIds(page); await back(page); const b = await openIds(page);
  check('뒤로 가기로 말하듯 추가 창 닫기', a.length === 1 && b.length === 0 && page.url().endsWith('#home'), { a, b, url: page.url() });
  if (!page.url().includes('index.html')) { await page.goto(base + '/index.html#home'); await page.waitForTimeout(700); }   // 예전 버전은 앱이 닫힘
  await page.evaluate(() => { openEvent(); setTimeout(() => askOk('지울까요?'), 50); }); await page.waitForTimeout(400);
  const c = await openIds(page); await back(page); const d = await openIds(page); await back(page); const e = await openIds(page);
  check('겹친 창은 위에서부터 하나씩 닫기', c.length === 2 && d.length === 1 && d[0] === 'dlgEvent' && e.length === 0, { c, d, e });
  await page.evaluate(() => openEvent()); await page.waitForTimeout(200);
  await page.evaluate(() => document.getElementById('dlgEvent').close()); await page.waitForTimeout(300);
  check('X로 닫은 뒤에는 기록이 남지 않음', await page.evaluate(() => !(history.state && history.state.sheet)), {});
  check('오류 없음 (뒤로 가기)', !errs.length, errs);
  await ctx.close();
});
await run('2', async () => { // 2. 왼쪽 메뉴도 뒤로 가기로 닫힘
  const { ctx, page, errs } = await phone('cal');
  await page.tap('#sideToggle'); await page.waitForTimeout(300);
  const a = await page.evaluate(() => document.getElementById('ncal').classList.contains('open'));
  await back(page);
  const b = await page.evaluate(() => document.getElementById('ncal').classList.contains('open'));
  check('뒤로 가기로 왼쪽 메뉴 닫기', a && !b, { a, b });
  check('오류 없음 (왼쪽 메뉴)', !errs.length, errs);
  await ctx.close();
});
await run('3', async () => { // 3. 좌우로 밀기: 월간은 한 달, 주간은 한 주, 일간은 하루
  const { ctx, page, errs } = await phone('cal');
  const swipe = sel => page.evaluate(sel => { const el = document.querySelector(sel), r = el.getBoundingClientRect(), x = r.left + r.width/2, y = r.top + 40;
    const T = cx => new Touch({ identifier:1, target:el, clientX:cx, clientY:y });
    el.dispatchEvent(new TouchEvent('touchstart', { touches:[T(x)], changedTouches:[T(x)], bubbles:true }));
    el.dispatchEvent(new TouchEvent('touchend', { touches:[], changedTouches:[T(x - 120)], bubbles:true })); }, sel);
  for (const [v, sel] of [['month', '#cal'], ['week', '#calAlt'], ['day', '#calAlt']]) {
    await page.evaluate(v => { selected = today; calView = v; renderCalendar(); }, v);
    const before = await page.evaluate(() => document.getElementById('calYm').textContent);
    await swipe(sel); const after = await page.evaluate(() => document.getElementById('calYm').textContent);
    check('밀어서 넘기기: ' + v, before !== after, { before, after });
  }
  check('오류 없음 (밀기)', !errs.length, errs);
  await ctx.close();
});
await run('4', async () => { // 4. 휴대폰 월간 달력: 일정 이름 위를 눌러도 그날을 고름(일정 창이 바로 열리지 않음)
  const { ctx, page, errs } = await phone('cal');
  const ds = await page.evaluate(() => { const d = addDays(today, 2); upsert('events', Object.assign(blankEvent(), { title:'시험 일정', date:d, start:'10:00', end:'11:00' })); calView = 'month'; renderCalendar(); return d; });
  await page.tap('#cal .day[data-date="' + ds + '"] [data-open-ev]'); await page.waitForTimeout(300);
  const r = await page.evaluate(() => ({ selected, open: [...document.querySelectorAll('dialog[open]')].length }));
  check('달력 칸의 일정 이름을 눌러도 그날 고르기', r.selected === ds && r.open === 0, r);
  check('오류 없음 (달력 칸)', !errs.length, errs);
  await ctx.close();
});
await run('5', async () => { // 5. 홈 화면 바로가기 #add: 말하듯 추가 창이 바로 열림
  const { ctx, page, errs } = await phone('add');
  const r = await openIds(page);
  check('#add 바로가기로 말하듯 추가 열기', r.length === 1 && r[0] === 'dlgSmart', r);
  check('오류 없음 (바로가기)', !errs.length, errs);
  await ctx.close();
});
await run('6', async () => { // 6. 창 맨 위를 아래로 끌면 닫힘, 조금만 끌면 그대로
  const { ctx, page, errs } = await phone('home');
  const drag = dist => page.evaluate(dist => { const d = document.querySelector('dialog[open]'), el = d.querySelector('.hd h3'), r = el.getBoundingClientRect(), x = r.left + 20, y = r.top + 5;
    const T = cy => new Touch({ identifier:1, target:el, clientX:x, clientY:cy });
    el.dispatchEvent(new TouchEvent('touchstart', { touches:[T(y)], changedTouches:[T(y)], bubbles:true }));
    for (let k = 1; k <= 5; k++) el.dispatchEvent(new TouchEvent('touchmove', { touches:[T(y + dist*k/5)], changedTouches:[T(y + dist*k/5)], bubbles:true }));
    el.dispatchEvent(new TouchEvent('touchend', { touches:[], changedTouches:[T(y + dist)], bubbles:true })); }, dist);
  await page.evaluate(() => openEvent()); await page.waitForTimeout(300);
  await drag(50); await page.waitForTimeout(300); const a = await openIds(page);
  await drag(200); await page.waitForTimeout(400); const b = await openIds(page);
  check('창을 아래로 끌어 닫기', a.length === 1 && b.length === 0, { a, b });
  check('오류 없음 (끌어 닫기)', !errs.length, errs);
  await ctx.close();
});
await run('7', async () => { // 7. 글자 크기(이 기기만): 「아주 크게」를 고르면 글자가 커지고 다시 열어도 그대로
  const { ctx, page, errs } = await phone('set');
  const h = () => page.evaluate(() => parseFloat(getComputedStyle(document.querySelector('#v-set h2')).fontSize));
  const a = await h(); await page.tap('#tsPick [data-ts="1.25"]'); await page.waitForTimeout(300); const b = await h();
  await page.reload({ waitUntil:'domcontentloaded' }); await page.waitForTimeout(700); const c = await h();
  const w = await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1);
  check('글자 크기 키우기와 기억하기', b > a * 1.2 && Math.abs(c - b) < 0.2 && w, { a, b, c, w });
  await page.waitForTimeout(3500);   // 앞 안내 문구가 사라질 때까지
  await page.tap('[data-tab="home"]'); await page.waitForTimeout(300);
  const toastText = await page.evaluate(() => { const t = document.getElementById('toast'); return t && t.classList.contains('show') ? t.textContent : ''; });
  check('다른 곳을 눌러도 글자 크기 안내가 다시 뜨지 않음', !/글자 크기/.test(toastText), { toastText });
  check('오류 없음 (글자 크기)', !errs.length, errs);
  await ctx.close();
});
await run('8', async () => { // 8. 일정을 지우며 확인 창에서 「확인」: 두 창이 한꺼번에 닫혀도 앱은 그대로
  const { ctx, page, errs } = await phone('home');
  const id = await page.evaluate(() => { const e = Object.assign(blankEvent(), { title:'지울 일정', date:today }); upsert('events', e); return S.events[S.events.length-1].id; });
  await page.evaluate(id => openEvent(S.events.find(x => x.id===id)), id); await page.waitForTimeout(300);
  await page.tap('#evDelete'); await page.waitForTimeout(300); await page.tap('#askOk'); await page.waitForTimeout(600);
  const r = { url: page.url(), open: await page.evaluate(() => document.querySelectorAll('dialog[open]').length).catch(() => -1) };
  check('지우기 확인 뒤에도 앱이 그대로', r.url.includes('index.html') && r.open === 0, r);
  check('오류 없음 (지우기)', !errs.length, errs);
  await ctx.close();
});
await run('10', async () => { // 10. 왼쪽 메뉴에서 「삭제된 일정 목록」을 누르면 설정 탭으로 가고, 되돌아가지 않음
  const { ctx, page, errs } = await phone('cal');
  await page.tap('#sideToggle'); await page.waitForTimeout(300);
  await page.evaluate(() => document.getElementById('calTrash').click()); await page.waitForTimeout(800);
  const r = await page.evaluate(() => ({ tab: document.querySelector('.view.on').id, hash: location.hash, y: Math.round(scrollY) }));
  check('메뉴에서 다른 탭으로 옮기면 그 탭에 머묾', r.tab === 'v-set' && r.hash === '#set' && r.y > 100, r);
  check('오류 없음 (메뉴에서 탭 옮기기)', !errs.length, errs);
  await ctx.close();
});
await run('9', async () => { // 9. 입력한 내용이 있으면 뒤로 가기·바깥 누르기로 닫기 전에 한 번 물어봄
  const { ctx, page, errs } = await phone('home');
  await page.evaluate(() => openEvent()); await page.waitForTimeout(300); await page.fill('#evTitle', '치과');
  await back(page); const a = await openIds(page);
  await back(page); const b = await openIds(page);
  await page.evaluate(() => document.getElementById('dlgEvent').dispatchEvent(new MouseEvent('click', { bubbles:true }))); await page.waitForTimeout(300); const c = await openIds(page);
  await page.tap('#askOk'); await page.waitForTimeout(500); const d = await openIds(page);
  check('입력한 창은 닫기 전에 묻기', [...a].sort().join() === 'dlgAsk,dlgEvent' && b.join() === 'dlgEvent' && [...c].sort().join() === 'dlgAsk,dlgEvent' && d.length === 0 && page.url().includes('index.html'), { a, b, c, d });
  check('오류 없음 (닫기 전 묻기)', !errs.length, errs);
  await ctx.close();
});
for (const when of ['2027-01-06T10:00:00+09:00', '2026-12-25T10:00:00+09:00']) await run('11-' + when.slice(0, 10), async () => { // 11. 오늘이 평일·공휴일일 때 모두 달력 보기가 오류 없이 그려짐
  const { ctx, page, errs } = await phone('cal', when);
  const views = [];
  for (const v of ['month', 'week', 'day', 'list']) { await page.evaluate(v => { calView = v; renderCalendar(); }, v); views.push(await page.evaluate(() => (document.getElementById('cal').hidden ? document.getElementById('calAlt') : document.getElementById('cal')).children.length)); }
  check('달력 네 가지 보기 (오늘 ' + when.slice(0, 10) + ')', views.every(n => n > 0) && !errs.length, { views, errs });
  await ctx.close();
});
await browser.close();
const fail = results.filter(x => !x).length;
console.log(fail ? fail + '개 실패' : '모두 통과 (' + results.length + '개)');
process.exit(fail ? 1 : 0);
