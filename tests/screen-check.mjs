/* 휴대폰·PC 화면 점검: 앱을 띄워 크기별로 화면을 찍고, 화면 밖으로 넘치거나 글자가 잘린 곳을 적어 줍니다.
   준비: npm i -D playwright && npx playwright install chromium
   실행: python -m http.server 8000  (다른 창에서)  →  node tests/screen-check.mjs http://127.0.0.1:8000 shots
   인자: 주소 저장폴더 [이름표] [글자배율 1.3=휴대폰 큰 글자] [크기 목록 360x800,390x844] [화면 home,cal,tt,kids,set,planner.html] */
import { chromium as pw } from 'playwright';
import fs from 'node:fs';
// usage: node shoot2.mjs BASE OUTDIR TAG [scale] [sizes] [pages]
const [base, outDir, tagArg, scaleArg, sizesArg, pagesArg] = process.argv.slice(2);
const tag = tagArg || 'shot';
fs.mkdirSync(outDir || 'shots', {recursive:true});
const scale = +(scaleArg||1);
const sizes = (sizesArg||'360x800,390x844,412x915').split(',').map(s => s.split('x').map(Number));
const pages = (pagesArg||'home,cal,tt,kids,set').split(',');
const browser = await pw.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
const report = {};
for (const [w,h] of sizes) {
  const mobile = w < 700;
  const ctx = await browser.newContext({ viewport:{width:w,height:h}, deviceScaleFactor:mobile?2:1, isMobile:mobile, hasTouch:mobile, locale:'ko-KR', timezoneId:'Asia/Seoul' });
  await ctx.route(u => !u.toString().startsWith(base), r => r.abort());
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error('PAGEERR', w, e.message));
  await page.goto(base + '/index.html#home', { waitUntil:'domcontentloaded' });
  await page.waitForTimeout(700);
  await page.evaluate(() => {
    try { addSample(); } catch(e) {}
    const n = Date.now(), ds = new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
    S.events.push({id:'x1'+n, title:'유나 치과 정기검진 및 불소도포 (평택 서울치과)', cat:'병원', memberId:(kids()[0]||{}).id, date:ds, start:'15:00', end:'16:00', repeat:'none', place:'평택 서울치과', memo:'', source:'family', u:n});
    S.events.push({id:'x2'+n, title:'가족 외식', cat:'일반', memberId:'', date:ds, start:'18:30', end:'20:00', repeat:'none', place:'', memo:'', source:'family', u:n});
    S.todos && S.todos.push({id:'t1'+n, title:'준비물 색종이 챙기기', memberId:'', due:ds, done:false, u:n});
    commit();
  });
  await page.evaluate(sc => {
    const st = document.createElement('style'); st.textContent = '.toast{display:none!important}'; document.head.appendChild(st);
    if (sc !== 1) {   // 휴대폰 글자 크기 키움 흉내: px 글자 크기를 sc배
      for (const ss of document.styleSheets) { try { for (const r of ss.cssRules) { const walk = r => { if (r.style && r.style.fontSize && /px$/.test(r.style.fontSize)) r.style.fontSize = (parseFloat(r.style.fontSize)*sc)+'px'; if (r.cssRules) for (const x of r.cssRules) walk(x); }; walk(r); } } catch(e){} }
      document.documentElement.style.fontSize = (16*sc)+'px';
    }
  }, scale);
  for (const t of pages) {
    if (t.endsWith('.html')) { await page.goto(base + '/' + t, { waitUntil:'domcontentloaded' }); await page.waitForTimeout(700); }
    else await page.evaluate(t => { try { showTab(t); } catch(e){ location.hash = t; } window.scrollTo(0,0); }, t);
    await page.waitForTimeout(350);
    await page.screenshot({ path: `${outDir}/${tag}-${w}-${t}.png` });
    await page.screenshot({ path: `${outDir}/${tag}-${w}-${t}-full.png`, fullPage: true });
    report[`${w}-${t}`] = await page.evaluate((W) => {
      const out = [];
      const root = document.querySelector('.view.on') || document.body;
      root.querySelectorAll('*').forEach(el => {
        const cs = getComputedStyle(el); if (cs.display==='none' || cs.visibility==='hidden') return;
        const r = el.getBoundingClientRect(); if (!r.width) return;
        const txt = (el.innerText||'').trim().replace(/\s+/g,' ').slice(0,24);
        let p = el.parentElement, inScroller = false; while (p) { const o = getComputedStyle(p).overflowX; if (o==='auto'||o==='scroll') { inScroller = true; break; } p = p.parentElement; }
        if (r.right > W + 1 && cs.position!=='fixed' && !inScroller) out.push(['overflowX', el.tagName+'.'+el.className, Math.round(r.right), txt]);
        if (el.children.length===0 && txt && (el.scrollHeight > el.clientHeight + 3) && ['hidden','clip'].includes(cs.overflowY)) out.push(['clipY', el.tagName+'.'+el.className, el.scrollHeight+'>'+el.clientHeight, txt]);
      });
      return { docW: document.documentElement.scrollWidth, issues: out.slice(0,30) };
    }, w);
  }
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify(report, null, 1));
