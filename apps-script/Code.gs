/**
 * 가족 캘린더 — 구글·네이버 일정 자동 가져오기 (Google Apps Script)
 * =====================================================================
 * 이 스크립트는 "내 구글 계정 안에서" 돌아갑니다.
 * 가족 캘린더 앱이 열릴 때 이 스크립트 주소를 부르면, 구글 캘린더(그리고 선택한 네이버 iCal 주소)의
 * 일정을 읽어서 돌려줍니다. 일정 데이터는 구글 → 앱으로만 흐르고 다른 서버를 거치지 않습니다.
 *
 * 설치 순서 (README 「자동 가져오기」에 그림 없이 자세히 있음)
 *  1) script.google.com → 새 프로젝트 → 이 파일 내용을 통째로 붙여넣기
 *  2) 아래 SECRET_KEY 를 아무도 모를 긴 문자열로 바꾸기
 *  3) 위쪽 함수 선택에서 test 를 고르고 ▶실행 → 권한 허용 → 실행 로그에서 일정 개수 확인
 *  4) 배포 → 새 배포 → 유형: 웹 앱 → 실행: 나 / 액세스 권한: 모든 사용자 → 배포 → 웹 앱 URL 복사
 *  5) 가족 캘린더 앱 ⚙️ 설정 → 「구글·네이버 일정 자동 가져오기」에 URL과 SECRET_KEY 입력
 *
 * 코드를 고친 뒤에는 배포 → 배포 관리 → ✏️ → 버전: 새 버전 → 배포 해야 반영됩니다(URL은 그대로).
 */

// ① 비밀 키 — 앱에 똑같이 넣습니다. 꼭 바꾸세요. (예: '아무도-모를-긴-문자열')
const SECRET_KEY = 'CHANGE-ME';

// ② 가져올 구글 캘린더. 'primary' = 내 기본 캘린더.
//    다른 캘린더는 이름(예: '첫째 학교') 또는 캘린더 ID를 넣으세요. listCalendars 를 실행하면 목록이 나옵니다.
const GOOGLE_CALENDARS = ['primary'];

// ③ 네이버 캘린더 iCal 주소 (있을 때만). 없으면 빈 칸 [] 그대로 두세요.
//    네이버 캘린더에서 iCal/구독용 주소를 받을 수 있으면 여기에 붙여넣습니다. 예: ['https://....ics']
const NAVER_ICS_URLS = [];

// ④ 가져올 기간 (오늘 기준 앞뒤 며칠)
const DAYS_BACK = 31;
const DAYS_AHEAD = 200;

const TZ = 'Asia/Seoul';

/** 앱이 부르는 입구 */
function doGet(e) {
  const p = (e && e.parameter) || {};
  if (!SECRET_KEY || SECRET_KEY === 'CHANGE-ME') return json_({ ok: false, error: 'Code.gs 의 SECRET_KEY 를 먼저 바꿔 주세요.' });
  if (p.key !== SECRET_KEY) return json_({ ok: false, error: '비밀 키가 맞지 않아요.' });

  const cache = CacheService.getScriptCache();
  if (p.fresh !== '1') {
    const hit = cache.get('feed');
    if (hit) return ContentService.createTextOutput(hit).setMimeType(ContentService.MimeType.JSON);
  }
  const text = JSON.stringify(buildFeed_());
  if (text.length < 95000) cache.put('feed', text, 300); // 5분 동안은 같은 결과 재사용 (할당량 절약)
  return ContentService.createTextOutput(text).setMimeType(ContentService.MimeType.JSON);
}

function buildFeed_() {
  const now = new Date();
  const from = new Date(now.getTime() - DAYS_BACK * 864e5);
  const to = new Date(now.getTime() + DAYS_AHEAD * 864e5);
  const res = { ok: true, at: now.toISOString(), events: [], ics: [], errors: [] };

  GOOGLE_CALENDARS.forEach(function (name) {
    try {
      const cal = name === 'primary'
        ? CalendarApp.getDefaultCalendar()
        : (CalendarApp.getCalendarById(name) || CalendarApp.getCalendarsByName(name)[0]);
      if (!cal) { res.errors.push('구글 캘린더를 찾지 못함: ' + name); return; }
      // getEvents 는 반복 일정을 날짜별로 펼쳐서 돌려줍니다.
      cal.getEvents(from, to).forEach(function (ev) { res.events.push(googleEvent_(ev)); });
    } catch (err) {
      res.errors.push('구글 ' + name + ': ' + err.message);
    }
  });

  NAVER_ICS_URLS.forEach(function (url, i) {
    try {
      const r = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true });
      if (r.getResponseCode() !== 200) { res.errors.push('네이버 iCal ' + (i + 1) + ': 응답 ' + r.getResponseCode()); return; }
      res.ics.push({ source: 'naver', text: trimIcs_(r.getContentText('UTF-8'), from) });
    } catch (err) {
      res.errors.push('네이버 iCal ' + (i + 1) + ': ' + err.message);
    }
  });
  return res;
}

function googleEvent_(ev) {
  const day = function (d, tz) { return Utilities.formatDate(d, tz || TZ, 'yyyy-MM-dd'); };
  const hm = function (d) { return Utilities.formatDate(d, TZ, 'HH:mm'); };
  const o = { source: 'google', title: ev.getTitle() || '(제목 없음)', place: ev.getLocation() || '',
              memo: stripHtml_(ev.getDescription() || '').slice(0, 300), start: '', end: '', endDate: '' };
  if (ev.isAllDayEvent()) {
    const stz = Session.getScriptTimeZone(); // 종일 일정 날짜는 스크립트 시간대 기준 자정
    const s = ev.getAllDayStartDate(), last = new Date(ev.getAllDayEndDate().getTime() - 864e5);
    o.date = day(s, stz);
    if (day(last, stz) > o.date) o.endDate = day(last, stz);
  } else {
    const s = ev.getStartTime(), e = ev.getEndTime();
    o.date = day(s); o.start = hm(s);
    if (day(e) === o.date) o.end = hm(e); else o.endDate = day(e);
  }
  o.uid = ev.getId() + '_' + o.date; // 반복 일정은 같은 ID를 공유하므로 날짜를 붙여 구분
  return o;
}

/** 네이버 iCal 은 과거 일정까지 전부 들어 있어서, 오래된 단발성 일정은 잘라서 보냄 */
function trimIcs_(text, from) {
  const cut = Utilities.formatDate(from, TZ, 'yyyyMMdd');
  const parts = text.replace(/\r?\n[ \t]/g, '').split('BEGIN:VEVENT');
  const keep = parts.slice(1).filter(function (b) {
    if (/\nRRULE/.test(b)) return true;
    const m = b.match(/\nDTSTART[^:\n]*:(\d{8})/);
    return !m || m[1] >= cut;
  });
  return parts[0] + keep.map(function (b) { return 'BEGIN:VEVENT' + b; }).join('');
}

function stripHtml_(s) {
  return s.replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').trim();
}

function json_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

/* ---------- 편집기에서 직접 실행하는 도우미 ---------- */

/** ▶ 처음 한 번 실행: 권한 허용 + 제대로 읽히는지 확인 */
function test() {
  const f = buildFeed_();
  Logger.log('구글 일정 %s개, 네이버 iCal %s개', f.events.length, f.ics.length);
  f.events.slice(0, 10).forEach(function (e) { Logger.log('%s %s %s', e.date, e.start || '종일', e.title); });
  if (f.errors.length) Logger.log('⚠️ ' + f.errors.join('\n'));
  if (SECRET_KEY === 'CHANGE-ME') Logger.log('⚠️ SECRET_KEY 를 바꿔 주세요.');
  else if (SECRET_KEY.length < 16) Logger.log('⚠️ SECRET_KEY 가 짧아요. 웹 앱 주소가 알려지면 맞혀 볼 수 있으니 16자 이상으로 바꿔 주세요.');
}

/** ▶ 내 구글 캘린더 이름·ID 목록 보기 (GOOGLE_CALENDARS 에 넣을 값 찾기) */
function listCalendars() {
  CalendarApp.getAllCalendars().forEach(function (c) { Logger.log('%s  →  %s', c.getName(), c.getId()); });
}
