/* GitHub 동기화 점검 (진짜 GitHub에 접속하지 않고 가짜 응답으로 확인)
   1) 앱이 모르는 항목이 데이터 파일에 있으면 지우지 않고 다시 쓰는지
   2) 더 새 버전 앱이 저장한 파일이면 저장을 멈추는지
   3) 다른 휴대폰이 같은 때 저장해 충돌(409)이 나면 다시 받아 합쳐서 저장하는지
   4) 인터넷이 끊겼을 때 오류가 아닌 '연결 대기'로 쉬운 말로 알려 주는지
   실행: python -m http.server 8000  →  node tests/sync-check.mjs http://127.0.0.1:8000 */
import { chromium as pw } from 'playwright';
const base = process.argv[2];
const browser = await pw.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
let failed = 0; const check = (ok, name) => { console.log((ok?'✅ ':'❌ ')+name); if(!ok) failed++; };
async function run(remote, opt = {}) {
  const ctx = await browser.newContext({ viewport:{width:390,height:844} });
  const puts = []; let putTry = 0;
  await ctx.route('**/*', async r => {
    const u = r.request().url();
    if (u.startsWith(base)) return r.continue();
    if (u.includes('api.github.com') && opt.offline) return r.abort('internetdisconnected');
    if (u.includes('api.github.com') && u.includes('family-data.json')) {
      if (r.request().method() === 'GET') return r.fulfill({ status:200, contentType:'application/json', body: JSON.stringify({ sha:'abc'+putTry, content: Buffer.from(JSON.stringify(remote)).toString('base64') }) });
      if (r.request().method() === 'PUT') {
        putTry++;
        if (opt.conflictOnce && putTry === 1) { remote = opt.conflictOnce(remote); return r.fulfill({ status:409, body:'{}' }); }   // 그 사이 다른 휴대폰이 저장함
        const b = JSON.parse(r.request().postData()); puts.push(JSON.parse(Buffer.from(b.content,'base64').toString())); return r.fulfill({ status:200, body:'{}' });
      }
    }
    return r.abort();
  });
  const page = await ctx.newPage();
  const errs = []; page.on('pageerror', e => errs.push(e.message));
  await page.goto(base + '/index.html', { waitUntil:'domcontentloaded' });
  await page.waitForTimeout(600);
  const res = await page.evaluate(async () => {
    localStorage.setItem(LS.token, 'test-token');
    S.gh = {owner:'o', repo:'family-data', branch:'main', path:'family-data.json', icsPath:''};
    upsert('todos', {id:'local1', title:'로컬 할 일', memberId:'', due:'', done:false});
    await new Promise(r => setTimeout(r, 50));
    await Sync.run();
    return { state: Sync.state, msg: Sync.msg, todos: S.todos.map(t => t.title) };
  });
  await ctx.close();
  return { res, puts, errs };
}
const base3 = { version:3, updatedAt:1, members:[], events:[], classes:[], todos:[{id:'r1', title:'원격 할 일', u:5}], notices:[], diaries:[], annivs:[], cals:[], shops:[], notes:[], wishes:[], comments:[], links:[], plans:[], deleted:[], imports:[] };
const a = await run(Object.assign({}, base3, { futureThing:[{id:'f1', x:1}] }));
check(a.puts.length===1 && !!a.puts[0].futureThing, '모르는 항목(futureThing)을 지우지 않고 저장');
check(a.puts[0] && a.puts[0].todos.length===2, '두 기기의 할 일을 합쳐서 저장');
check(!a.errs.length, '페이지 오류 없음');
const b = await run(Object.assign({}, base3, { version:4 }));
check(b.puts.length===0 && b.res.state==='err', '새 버전 앱이 저장한 파일이면 저장하지 않음');
const c = await run(base3, { conflictOnce: rm => Object.assign({}, rm, { todos: rm.todos.concat([{id:'r2', title:'다른 휴대폰 할 일', u:9}]) }) });
check(c.puts.length===1 && ['로컬 할 일','원격 할 일','다른 휴대폰 할 일'].every(t => c.puts[0].todos.some(x => x.title===t)), '동시에 저장해 충돌하면 다시 합쳐서 저장 (세 할 일 모두 남음)');
const d = await run(base3, { offline:true });
check(d.res.state==='net' && /인터넷/.test(d.res.msg) && d.res.todos.includes('로컬 할 일'), '인터넷이 끊기면 오류가 아닌 "연결 대기"로 알리고 이 휴대폰 내용은 그대로');
await browser.close();
process.exit(failed ? 1 : 0);
