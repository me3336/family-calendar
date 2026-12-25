#!/usr/bin/env python3
"""
네이버 캘린더 읽기·등록 (CalDAV)

[내 PC에서 조회]  — 비밀번호는 환경변수 또는 .env 에서만 읽습니다
  python naver_caldav.py calendars [--json]
  python naver_caldav.py events --days 14 [--cal 가족] [--json]
  python naver_caldav.py events --from 2027-01-01 --to 2027-01-31
  환경변수: NAVER_CALDAV_USER (아이디, @naver.com 제외) / NAVER_APP_PASSWORD (애플리케이션 비밀번호)
  events 는 반복 일정 계산에 python-dateutil 이 필요합니다: python -m pip install python-dateutil

[자동 저장] 네이버 캘린더 → naver.ics  (GitHub Actions 에서 한 시간마다 실행)

네이버 캘린더의 CalDAV(휴대폰 기본 캘린더 동기화에 쓰는 방식)로 일정을 읽어서
가족 캘린더 앱이 읽을 수 있는 .ics 파일 하나로 저장합니다. 표준 라이브러리만 씁니다.

환경 변수 (GitHub 저장소 Settings → Secrets and variables → Actions)
  NAVER_ID         네이버 아이디                  (Secret)
  NAVER_PW         네이버 비밀번호 또는 애플리케이션 비밀번호 (Secret, 2단계 인증 사용 시 필수)
                   NAVER_APP_PASSWORD 로 넣어도 됩니다 (코드·커밋에 비밀번호를 적지 마세요)
  NAVER_CALENDARS  가져올 캘린더 이름, 쉼표로 구분 (Variable, 비우면 전체)
  NAVER_CALDAV_URL 서버 주소 (기본 https://caldav.calendar.naver.com/)

사용: python3 naver_caldav.py naver.ics
      python3 naver_caldav.py naver.ics --put 새일정.ics --calendar 가족   (일정 등록, PUT)
      python3 naver_caldav.py naver.ics --outbox naver-outbox.json        (앱이 남긴 등록·삭제 요청 처리)
  calendars·events 명령은 읽기만 하고, --put·--outbox 는 네이버 캘린더에 일정을 쓰거나 지웁니다.
401 이면 아이디 뒤에 @naver.com 을 붙여 한 번 더 시도합니다.
"""
import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

BASE = os.environ.get("NAVER_CALDAV_URL", "").strip() or "https://caldav.calendar.naver.com/"
DAYS_BACK, DAYS_AHEAD = 31, 200
NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:caldav", "a": "http://apple.com/ns/ical/"}
KST = dt.timezone(dt.timedelta(hours=9), "KST")   # 한국은 서머타임이 없어 고정 +9시간
WEEK = "월화수목금토일"


class AuthError(Exception):
    pass


def fail(msg):
    print("❌ " + msg, file=sys.stderr)
    sys.exit(1)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """자동 이동을 끔: 인증 헤더가 다른 서버로 따라가지 않게 request() 에서 주소를 확인한 뒤 이동합니다."""
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def check_url(url):
    """비밀번호는 처음 정한 서버(또는 https 의 naver.com)로만 보냅니다."""
    u, b = urlsplit(url), urlsplit(BASE)
    host = u.hostname or ""
    same = (u.scheme, u.hostname, u.port) == (b.scheme, b.hostname, b.port)
    if same and (u.scheme == "https" or host in ("localhost", "127.0.0.1")):
        return
    if u.scheme == "https" and u.port in (None, 443) and host.endswith(".naver.com") and (b.hostname or "").endswith(".naver.com"):
        return
    fail(f"허용하지 않은 주소라 접속하지 않았습니다: {u.scheme}://{host}")


def request(method, url, auth, depth=0, body=None, hops=3, ctype="application/xml; charset=utf-8", ok=()):
    check_url(url)
    req = urllib.request.Request(
        url, method=method, data=body.encode("utf-8") if body else None,
        headers={"Authorization": auth, "Depth": str(depth), "Content-Type": ctype,
                 "User-Agent": "family-calendar-naver-sync"})
    try:
        with OPENER.open(req, timeout=60) as resp:
            data = resp.read()
            if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:   # XML 엔티티 공격 방지
                fail(f"{method} {url} → 예상하지 못한 XML 응답")
            return data
    except urllib.error.HTTPError as e:
        if e.code in ok:
            return b""
        if e.code in (301, 302, 307, 308) and hops and e.headers.get("Location"):
            return request(method, urljoin(url, e.headers["Location"]), auth, depth, body, hops - 1, ctype, ok)
        if e.code == 401:
            raise AuthError(f"{method} {url} → 401")
        if e.code == 403:
            fail(f"{method} {url} → {e.code}: 네이버 아이디/비밀번호를 확인하세요. "
                 "2단계 인증을 쓰면 네이버 보안설정에서 만든 '애플리케이션 비밀번호'를 넣어야 합니다.")
        fail(f"{method} {url} → HTTP {e.code}")
    except urllib.error.URLError as e:
        fail(f"{method} {url} → 연결 실패: {e.reason}")


def href_in(xml, path):
    el = ET.fromstring(xml).find(path, NS)
    return el.text.strip() if el is not None and el.text else None


PROP = '<?xml version="1.0" encoding="utf-8"?><d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop>{}</d:prop></d:propfind>'


def list_calendars(auth):
    principal = href_in(request("PROPFIND", BASE, auth, 0, PROP.format("<d:current-user-principal/>")),
                        ".//d:current-user-principal/d:href")
    principal = urljoin(BASE, principal) if principal else BASE
    home = href_in(request("PROPFIND", principal, auth, 0, PROP.format("<c:calendar-home-set/>")),
                   ".//c:calendar-home-set/d:href")
    home = urljoin(principal, home) if home else principal
    xml = request("PROPFIND", home, auth, 1, PROP.format("<d:resourcetype/><d:displayname/><a:calendar-color/>")
                  .replace("<d:propfind ", '<d:propfind xmlns:a="http://apple.com/ns/ical/" '))
    cals = []
    for r in ET.fromstring(xml).findall("d:response", NS):
        if r.find(".//d:resourcetype/c:calendar", NS) is None:
            continue
        name = (r.findtext(".//d:displayname", default="", namespaces=NS) or "").strip()
        color = (r.findtext(".//a:calendar-color", default="", namespaces=NS) or "").strip()
        url = urljoin(home, r.findtext("d:href", namespaces=NS).strip())
        cals.append({"name": name or "(이름 없음)", "color": color[:7], "path": urlsplit(url).path, "url": url})
    return cals


def find_calendars(auth):
    return [(c["name"], c["url"]) for c in list_calendars(auth)]


def fetch_events(auth, url, start, end):
    body = ('<?xml version="1.0" encoding="utf-8"?>'
            '<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
            '<d:prop><c:calendar-data/></d:prop><c:filter><c:comp-filter name="VCALENDAR">'
            f'<c:comp-filter name="VEVENT"><c:time-range start="{start}" end="{end}"/></c:comp-filter>'
            '</c:comp-filter></c:filter></c:calendar-query>')
    xml = request("REPORT", url, auth, 1, body)
    out, hrefs = [], []
    root = ET.fromstring(xml)
    for r in root.findall("d:response", NS):
        data = r.find(".//c:calendar-data", NS)
        if data is not None and (data.text or "").strip():
            text = data.text.replace("\r\n", "\n")
            out += re.findall(r"BEGIN:VEVENT\n.*?\nEND:VEVENT", text, flags=re.S)
        else:   # 네이버는 href 목록만 주는 경우가 있어 일정 파일을 하나씩 GET
            h = (r.findtext("d:href", namespaces=NS) or "").strip()
            if h and not h.endswith("/"):
                hrefs.append(urljoin(url, h))
    with ThreadPoolExecutor(4) as pool:   # 그 사이 지워진 일정(404)은 건너뜀
        texts = list(pool.map(lambda h: request("GET", h, auth, ok=(404, 410)), hrefs))
    for raw in texts:
        text = raw.decode("utf-8", "replace").replace("\r\n", "\n")
        out += re.findall(r"BEGIN:VEVENT\n.*?\nEND:VEVENT", text, flags=re.S)
    # 한 회차를 고치면 같은 일정이 같은 때에 두 번 오는 경우가 있어 뒤의 것만 남김
    line = lambda k, ev: (re.search(r"\n" + k + r"[^:\n]*:(.*)", ev) or [None, ""])[1].strip()
    kept = {}
    for n, ev in enumerate(out):
        kept[(line("UID", ev), line("DTSTART", ev)) if line("RECURRENCE-ID", ev) else n] = ev
    return list(kept.values())


def put_event(auth, cal_url, ics_path=None, text=None):
    """일정 하나(.ics, VCALENDAR 전체)를 캘린더에 등록. UID 가 같으면 덮어씁니다."""
    if text is None:
        text = open(ics_path, encoding="utf-8").read()
    text = text.replace("\r\n", "\n")
    m = re.search(r"\nUID:(.+)", "\n" + text)
    if not m:
        fail("일정 파일에 UID 가 없습니다.")
    uid = file_uid(m.group(1))
    request("PUT", ics_url(cal_url, uid), auth,
            body=text.replace("\n", "\r\n"), ctype="text/calendar; charset=utf-8")
    print(f"✅ 등록: {uid}")


def file_uid(raw):
    return re.sub(r"[^A-Za-z0-9._-]", "_", raw.strip())


def ics_url(cal_url, uid):
    return urljoin(cal_url if cal_url.endswith("/") else cal_url + "/", uid + ".ics")


def delete_event(auth, cal_url, uid):
    """네이버 캘린더에서 일정 하나를 지움. 이미 없으면(404) 성공으로 봅니다."""
    request("DELETE", ics_url(cal_url, file_uid(uid)), auth, ok=(404, 410))
    print(f"🗑 삭제: {uid}")


def ical_text(v):
    return v.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")


# ---------------------------------------------------------------- 조회 명령 (calendars / events)
def load_env():
    """naver-sync/.env 가 있으면 읽음. 이미 있는 환경변수가 우선이고, .env 는 .gitignore 로 제외됩니다."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.isfile(path):
        return
    for line in open(path, encoding="utf-8-sig"):
        k, eq, v = line.strip().partition("=")
        if eq and not k.startswith("#") and k.strip().startswith("NAVER_"):
            v = v.strip()
            if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            os.environ.setdefault(k.strip(), v)


def credentials():
    uid = (os.environ.get("NAVER_CALDAV_USER") or os.environ.get("NAVER_ID") or "").strip()
    pw = os.environ.get("NAVER_APP_PASSWORD") or os.environ.get("NAVER_PW") or ""
    if not uid or not pw:
        fail("아이디와 애플리케이션 비밀번호가 없습니다. 환경변수 NAVER_CALDAV_USER, NAVER_APP_PASSWORD 를 먼저 설정하세요.")
    return uid, pw


def login(finder):
    """(인증 헤더, 캘린더 목록). 401 이면 @naver.com 을 붙여 한 번 더 시도합니다."""
    uid, pw = credentials()
    for name in [uid] + ([uid + "@naver.com"] if "@" not in uid else []):
        auth = "Basic " + base64.b64encode(f"{name}:{pw}".encode("utf-8")).decode("ascii")
        try:
            return auth, finder(auth)
        except AuthError:
            pass
    fail("로그인이 거절됐습니다(401). 일반 비밀번호가 아니라 네이버 보안설정에서 만든 '애플리케이션 비밀번호'인지, "
         "그 비밀번호를 만든 계정의 아이디가 맞는지 확인하세요.")


def parse_vevent(text):
    """VEVENT 본문 → [(속성, 매개변수, 값)]. 접힌 줄을 펴고, VALARM 같은 안쪽 묶음은 뺍니다."""
    props, inner = [], 0
    for line in re.sub(r"\n[ \t]", "", text).split("\n"):
        m = re.match(r'([A-Za-z0-9-]+)((?:;[^=:;]+=(?:"[^"]*"|[^;:]*))*):(.*)', line)
        if not m:
            continue
        name, value = m[1].upper(), m[3]
        if name in ("BEGIN", "END"):
            if value.strip().upper() != "VEVENT":
                inner += 1 if name == "BEGIN" else -1
            continue
        if not inner:
            params = {k.upper(): v.strip('"') for k, v in re.findall(r';([^=:;]+)=("[^"]*"|[^;:]*)', m[2])}
            props.append((name, params, value))
    return props


def zone(tzid):
    if not tzid or tzid in ("Asia/Seoul", "Korea Standard Time"):
        return KST
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(tzid)
    except Exception:
        try:   # 윈도우 파이썬에는 시간대 자료가 없어 dateutil 에 든 자료를 씀
            from dateutil.zoneinfo import get_zonefile_instance
            tz = get_zonefile_instance().get(tzid)
        except ImportError:
            tz = None
        if tz is None:
            print(f"⚠️ 모르는 시간대 {tzid} → 한국 시간으로 봅니다.", file=sys.stderr)
        return tz or KST


def parse_time(value, params):
    """→ (시간대 없는 현지 시각, 시간대, 종일 여부)"""
    v = value.strip()
    if "T" not in v:
        return dt.datetime.strptime(v[:8], "%Y%m%d"), KST, True
    t = dt.datetime.strptime(v[:15], "%Y%m%dT%H%M%S")
    return t, dt.timezone.utc if v.endswith("Z") else zone(params.get("TZID")), False


def parse_duration(v):
    m = re.fullmatch(r"([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m:
        return dt.timedelta(0)
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return dt.timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s) * (-1 if m[1] == "-" else 1)


# 한국 음력 1940~2060년. 한 해에 다섯 글자(16진수): 큰달(30일) 비트 + 윤달 번호<<13
LUNAR0, LUNAR_NEW_YEAR = 1940, dt.date(1940, 2, 8)
LUNAR = ("0052b0ca5b0096d00b6a09b5400ba400b4905a9300a950f52b0052d00aad0b56a00db200da407d4900d4a11a9500a9600556"
         "0cab500ad5006d208ea500ea500e4a06c9600a9b0f5560056a00b590b75200752007250964b00a4b112ab002ad0056b0cb69"
         "00da900d9209b2500d2515a4d00a56002b60d5ad006d400da90bd9200e9200d2606a5600a57112b600b5a006d40aec900749"
         "00693095270052b00a5b0555a0036a0fb5500ba400b490ba9300a950052d06a5d00aad135aa005d200da50bd4900d4a00a95"
         "0952d0055600ab5055aa006d20cea500ea500e4a0ac9600c9b0055a06ad500b69177520075200b250d64b00a4b004ab0a55b"
         "0056d00b6905b5200d920fd2500d2500a4d0b4ad002b6005b506da900dc911d9200e9200d260ca5600a57004d6086b5006d5"
         "00ec9")


def lunar_months():
    """[(음력 해, 달, 윤달 여부, 그달 1일의 양력 날짜, 날 수)]"""
    out, day = [], LUNAR_NEW_YEAR
    for i in range(0, len(LUNAR), 5):
        v = int(LUNAR[i:i + 5], 16)
        leap, order = v >> 13, []
        for mon in range(1, 13):
            order += [(mon, False)] + ([(mon, True)] if mon == leap else [])
        for k, (mon, is_leap) in enumerate(order):
            size = 30 if v >> k & 1 else 29
            out.append((LUNAR0 + i // 5, mon, is_leap, day, size))
            day += dt.timedelta(days=size)
    return out


def lunar_yearly(start, rule):
    """네이버 음력 반복: DTSTART 는 첫 회의 양력 날짜이고, 해마다 같은 음력 날짜에 돌아옵니다.
    (RRULE 의 BYMONTH/BYMONTHDAY 는 첫 회 양력 날짜일 뿐이라 쓰지 않음) 범위 밖이면 None"""
    months = lunar_months()
    here = [x for x in months if x[3] <= start.date() < x[3] + dt.timedelta(days=x[4])]
    if not here:
        return None
    year, mon, _, first, _ = here[0]
    dom = (start.date() - first).days + 1
    get = lambda k: (re.search(r"(?:^|[;:])" + k + r"=(\w+)", rule, re.I) or [None, ""])[1]
    step, count, until = int(get("INTERVAL") or 1), int(get("COUNT") or 0), get("UNTIL")[:8]
    days = [start]
    for y, m, leap, d1, size in months:
        if m == mon and not leap and y > year and (y - year) % step == 0:   # 30일이 없는 달은 29일
            days.append(dt.datetime.combine(d1 + dt.timedelta(days=min(dom, size) - 1), start.time()))
    if until:
        days = [t for t in days if t.strftime("%Y%m%d") <= until]
    return days[:count] if count else days


def unescape(v):
    return re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], v).strip()


def expand(vevents, first, last):
    """VEVENT 문자열들 → first~last(날짜, 둘 다 포함)에 걸치는 일정. 반복·제외일·한 회차만 고친 일정을 반영합니다."""
    try:
        from dateutil.rrule import rruleset, rrulestr
    except ImportError:
        fail("python-dateutil 이 필요합니다: python -m pip install python-dateutil")
    lo = dt.datetime.combine(first, dt.time(), KST)
    hi = dt.datetime.combine(last + dt.timedelta(days=1), dt.time(), KST)
    masters, changed = [], {}
    for text in vevents:
        props = parse_vevent(text)
        one = {}
        for n, p, v in props:
            one.setdefault(n, (v, p))
        if "DTSTART" not in one:
            continue
        start, tz, allday = parse_time(*one["DTSTART"])
        if "DTEND" in one:
            e, etz, _ = parse_time(*one["DTEND"])
            length = e.replace(tzinfo=etz) - start.replace(tzinfo=tz)
        elif "DURATION" in one:
            length = parse_duration(one["DURATION"][0])
        else:
            length = dt.timedelta(days=1 if allday else 0)
        if allday:
            length = max(length, dt.timedelta(days=1))
        ev = {"uid": one.get("UID", ("",))[0].strip(), "start": start, "tz": tz, "allday": allday,
              "length": max(length, dt.timedelta(0)), "one": one, "props": props}
        if "RECURRENCE-ID" in one:
            t, rtz, day = parse_time(*one["RECURRENCE-ID"])
            changed[(ev["uid"], t.date() if day else t.replace(tzinfo=rtz).astimezone(dt.timezone.utc))] = ev
        else:
            masters.append(ev)

    out = []

    def add(ev, start, repeating):
        s = start.replace(tzinfo=ev["tz"]).astimezone(KST)
        e = s + ev["length"]
        if s >= hi or (e <= lo and not (s == e == lo)) or ev["one"].get("STATUS", ("",))[0].upper() == "CANCELLED":
            return
        text = lambda k: unescape(ev["one"].get(k, ("",))[0])
        out.append({"title": text("SUMMARY") or "(제목 없음)", "allDay": ev["allday"],
                    "start": s.date().isoformat() if ev["allday"] else s.isoformat(timespec="minutes"),
                    "end": (e.date() - dt.timedelta(days=1)).isoformat() if ev["allday"] else e.isoformat(timespec="minutes"),
                    "location": text("LOCATION"), "description": text("DESCRIPTION"),
                    "recurring": repeating, "uid": ev["uid"]})

    for ev in masters:
        start, tz = ev["start"], ev["tz"]
        key = lambda t: t.date() if ev["allday"] else t.replace(tzinfo=tz).astimezone(dt.timezone.utc)
        rules = [v for n, _, v in ev["props"] if n == "RRULE"]
        rdates = [parse_time(v, p) for n, p, vs in ev["props"] if n == "RDATE" and p.get("VALUE") != "PERIOD" for v in vs.split(",")]
        times = [start]
        if rules or rdates:
            rs = rruleset()
            rs.rdate(start)
            for t, z, day in rdates:
                rs.rdate(t if day else t.replace(tzinfo=z).astimezone(tz).replace(tzinfo=None))
            lunar = ev["one"].get("X-NAVER-LUNAR-DATE", ("",))[0].strip().upper() == "TRUE"
            for rule in rules:
                if lunar and "FREQ=YEARLY" in rule.upper():
                    found = lunar_yearly(start, rule)
                    if found:
                        for t in found:
                            rs.rdate(t)
                        continue
                    print("⚠️ 음력 계산 범위(1940~2060년) 밖의 일정이 있어 양력으로 표시합니다.", file=sys.stderr)
                m = re.search(r"UNTIL=(\d{8}(?:T\d{6}Z?)?)", rule, re.I)
                if m:   # 끝나는 때를 일정과 같은 현지 시각으로 맞춤
                    t, _, day = parse_time(m[1], {})
                    if day:
                        t += dt.timedelta(hours=23, minutes=59, seconds=59)
                    elif m[1].upper().endswith("Z") and not ev["allday"]:
                        t = t.replace(tzinfo=dt.timezone.utc).astimezone(tz).replace(tzinfo=None)
                    rule = rule.replace(m[0], "UNTIL=" + t.strftime("%Y%m%dT%H%M%S"))
                try:
                    rs.rrule(rrulestr(rule.strip(), dtstart=start))
                except ValueError:
                    print("⚠️ 해석하지 못한 반복 규칙이 있어 첫 일정만 표시합니다.", file=sys.stderr)
            margin = ev["length"] + dt.timedelta(days=1)   # 시간대 차이만큼 넉넉히 뽑고 add() 에서 정확히 거름
            times = rs.between(lo.replace(tzinfo=None) - margin, hi.replace(tzinfo=None) + dt.timedelta(days=1), inc=True)
        skip = {t.date() if day or ev["allday"] else t.replace(tzinfo=z).astimezone(dt.timezone.utc)
                for n, p, vs in ev["props"] if n == "EXDATE" for t, z, day in [parse_time(v, p) for v in vs.split(",") if v.strip()]}
        for t in times:
            k = key(t)
            if k in skip or t.date() in skip or (ev["uid"], k) in changed:
                continue
            add(ev, t, bool(rules or rdates))
    for ev in changed.values():
        add(ev, ev["start"], True)
    return out


def cli():
    day = lambda v: dt.date.fromisoformat(v)
    ap = argparse.ArgumentParser(prog="naver_caldav.py", description="네이버 캘린더 조회 (CalDAV). 이 명령들은 읽기만 합니다 (등록·삭제는 --put·--outbox)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calendars", help="캘린더 목록(이름·색상·경로)")
    e = sub.add_parser("events", help="기간 일정 조회 (반복 일정 펼침, 한국 시간)")
    e.add_argument("--days", type=int, help="시작일부터 며칠 (기본 14)")
    e.add_argument("--from", dest="first", type=day, metavar="YYYY-MM-DD", help="시작일 (기본 오늘)")
    e.add_argument("--to", dest="last", type=day, metavar="YYYY-MM-DD", help="마지막 날 (그날 포함)")
    e.add_argument("--cal", action="append", default=[], help="캘린더 이름 일부. 여러 개는 쉼표나 반복해서")
    for p in (c, e):
        p.add_argument("--json", action="store_true", help="JSON 으로 출력")
    a = ap.parse_args()
    if a.cmd == "events":
        if a.last and a.days is not None:
            ap.error("--days 와 --to 는 함께 쓸 수 없습니다.")
        if a.days is not None and a.days < 1:
            ap.error("--days 는 1 이상이어야 합니다.")
        first = a.first or dt.datetime.now(KST).date()
        last = a.last or first + dt.timedelta(days=(a.days or 14) - 1)
        if last < first:
            ap.error("--to 가 시작일보다 빠릅니다.")
    load_env()
    auth, cals = login(list_calendars)

    if a.cmd == "calendars":
        if a.json:
            print(json.dumps([{k: x[k] for k in ("name", "color", "path")} for x in cals], ensure_ascii=False, indent=2))
        else:
            for x in cals:
                print(f"{x['name']}\t{x['color'] or '-'}\t{x['path']}")
            print(f"캘린더 {len(cals)}개")
        return

    want = [w.strip() for v in a.cal for w in v.split(",") if w.strip()]
    if want:
        names = ", ".join(x["name"] for x in cals)
        cals = [x for x in cals if any(w in x["name"] for w in want)]
        if not cals:
            fail(f"'{', '.join(want)}' 이(가) 들어간 캘린더가 없습니다. 있는 캘린더: {names}")
    utc = lambda d: (dt.datetime.combine(d, dt.time(), KST)).astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # 종일 일정이 경계에서 빠지지 않게 하루씩 넓게 요청하고, 정확한 기간은 expand() 가 거름
    start, end = utc(first - dt.timedelta(days=1)), utc(last + dt.timedelta(days=2))
    rows = []
    for x in cals:
        rows += [{"calendar": x["name"], **ev} for ev in expand(fetch_events(auth, x["url"], start, end), first, last)]
    rows.sort(key=lambda r: (r["start"][:10], not r["allDay"], r["start"], r["title"]))
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    shown = None
    for r in rows:
        d = max(r["start"][:10], first.isoformat())   # 앞에서 이어진 일정은 조회 첫날에 표시
        if d != shown:
            print(f"\n{d} ({WEEK[dt.date.fromisoformat(d).weekday()]})")
            shown = d
        if r["allDay"]:
            when = "종일" + (f" ({r['start'][5:]}~{r['end'][5:]})" if r["end"] != r["start"] else "")
        else:
            same = r["start"][:10] == r["end"][:10]
            when = f"{r['start'][11:16] if r['start'][:10] == d else r['start'][5:16].replace('T', ' ')}~{r['end'][11:16] if same else r['end'][5:16].replace('T', ' ')}"
        print(f"  {when}  {r['title']}" + (f"  @{r['location']}" if r["location"] else "") + ("  ↻" if r["recurring"] else "") + f"  [{r['calendar']}]")
    print(f"\n{first} ~ {last}: 일정 {len(rows)}개")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) < 2:
        fail("사용법: python naver_caldav.py calendars | events --days 14 | naver.ics")
    if sys.argv[1] in ("calendars", "events", "-h", "--help"):
        return cli()
    args = sys.argv[1:]
    out_path = args[0]
    opt = lambda k: args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else ""
    put_file, cal_opt = opt("--put"), opt("--calendar")
    auth, cals = login(find_calendars)
    want = [s.strip() for s in (cal_opt or os.environ.get("NAVER_CALENDARS", "")).split(",") if s.strip()]

    now = dt.datetime.now(dt.timezone.utc)
    start = (now - dt.timedelta(days=DAYS_BACK)).strftime("%Y%m%dT000000Z")
    end = (now + dt.timedelta(days=DAYS_AHEAD)).strftime("%Y%m%dT000000Z")

    if not cals:
        fail("캘린더를 하나도 찾지 못했습니다.")
    print("찾은 캘린더: " + ", ".join(n for n, _ in cals))
    if want and "--outbox" not in args:
        cals = [c for c in cals if any(w in c[0] for w in want)]   # 이름 일부만 맞아도 선택 (예: 가족)
        if not cals:
            fail("지정한 이름이 들어간 캘린더가 없습니다.")
    outbox = opt("--outbox")
    if outbox:   # 앱이 적어 둔 등록 요청(naver-outbox.json)을 모두 올리고, 실패한 것만 남김
        target = [c for c in cals if any(w in c[0] for w in [x for x in [cal_opt or os.environ.get("NAVER_WRITE_CALENDAR", "가족")] if x])]
        if len(target) != 1:
            fail("등록할 캘린더를 하나로 못 정했어요 (NAVER_WRITE_CALENDAR 변수에 이름을 적어 주세요): " + ", ".join(c[0] for c in target or cals))
        try:
            items = json.load(open(outbox, encoding="utf-8"))
        except (OSError, ValueError):
            items = []
        left = []
        for it in items:
            try:
                if it.get("del"):
                    delete_event(auth, target[0][1], it["del"])
                else:
                    put_event(auth, target[0][1], text=it["ics"])
            except SystemExit:
                left.append(it)
        json.dump(left, open(outbox, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"등록 {len(items) - len(left)}건, 남음 {len(left)}건")
        return
    if put_file:
        if len(cals) != 1:
            fail("--put 은 캘린더 하나만 골라야 합니다: --calendar 이름 (현재 %d개 선택)" % len(cals))
        put_event(auth, cals[0][1], put_file)
        return

    events = {}
    for name, url in cals:
        got = fetch_events(auth, url, start, end)
        print(f"  {name}: 일정 {len(got)}개")
        for ev in got:
            ev = ev.replace("BEGIN:VEVENT\n", "BEGIN:VEVENT\nX-FAMILY-CALNAME:" + ical_text(name) + "\n", 1)
            key = (re.search(r"\nUID[^:\n]*:(.*)", "\n" + ev) or [None, ev[:80]])[1]
            rid = re.search(r"\nRECURRENCE-ID[^:\n]*:(.*)", "\n" + ev)
            events[(key.strip(), rid.group(1).strip() if rid else "")] = ev

    # 매번 같은 순서로 써서, 일정이 안 바뀌면 파일도 안 바뀌게 (불필요한 커밋 방지)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//family-calendar//naver-sync//KO", "X-WR-CALNAME:네이버 캘린더"]
    for k in sorted(events):
        lines.append(events[k])
    lines.append("END:VCALENDAR")
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(lines).replace("\r\n", "\n").replace("\n", "\r\n") + "\r\n")
    print(f"✅ 일정 {len(events)}개를 {out_path} 에 저장했습니다.")


if __name__ == "__main__":
    main()
