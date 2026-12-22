#!/usr/bin/env python3
"""
네이버 캘린더 → naver.ics  (GitHub Actions 에서 한 시간마다 실행)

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
401 이면 아이디 뒤에 @naver.com 을 붙여 한 번 더 시도합니다.
"""
import base64
import datetime as dt
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urljoin

BASE = os.environ.get("NAVER_CALDAV_URL", "").strip() or "https://caldav.calendar.naver.com/"
DAYS_BACK, DAYS_AHEAD = 31, 200
NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:caldav"}


class AuthError(Exception):
    pass


def fail(msg):
    print("❌ " + msg, file=sys.stderr)
    sys.exit(1)


def request(method, url, auth, depth=0, body=None, hops=3, ctype="application/xml; charset=utf-8", ok=()):
    req = urllib.request.Request(
        url, method=method, data=body.encode("utf-8") if body else None,
        headers={"Authorization": auth, "Depth": str(depth), "Content-Type": ctype,
                 "User-Agent": "family-calendar-naver-sync"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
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


def find_calendars(auth):
    principal = href_in(request("PROPFIND", BASE, auth, 0, PROP.format("<d:current-user-principal/>")),
                        ".//d:current-user-principal/d:href")
    principal = urljoin(BASE, principal) if principal else BASE
    home = href_in(request("PROPFIND", principal, auth, 0, PROP.format("<c:calendar-home-set/>")),
                   ".//c:calendar-home-set/d:href")
    home = urljoin(principal, home) if home else principal
    xml = request("PROPFIND", home, auth, 1, PROP.format("<d:resourcetype/><d:displayname/>"))
    cals = []
    for r in ET.fromstring(xml).findall("d:response", NS):
        if r.find(".//d:resourcetype/c:calendar", NS) is None:
            continue
        name = (r.findtext(".//d:displayname", default="", namespaces=NS) or "").strip()
        cals.append((name or "(이름 없음)", urljoin(home, r.findtext("d:href", namespaces=NS).strip())))
    return cals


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
            if h.lower().endswith(".ics"):
                hrefs.append(urljoin(url, h))
    for h in hrefs:
        try:
            text = request("GET", h, auth).decode("utf-8", "replace").replace("\r\n", "\n")
        except AuthError:
            raise
        out += re.findall(r"BEGIN:VEVENT\n.*?\nEND:VEVENT", text, flags=re.S)
    return out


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


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) < 2:
        fail("사용법: python3 naver_caldav.py naver.ics")
    args = sys.argv[1:]
    out_path = args[0]
    opt = lambda k: args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else ""
    put_file, cal_opt = opt("--put"), opt("--calendar")
    uid = os.environ.get("NAVER_ID", "").strip()
    pw = os.environ.get("NAVER_APP_PASSWORD") or os.environ.get("NAVER_PW", "")
    if not uid or not pw:
        fail("NAVER_ID 와 NAVER_APP_PASSWORD(또는 NAVER_PW) 가 비어 있습니다.")
    ids = [uid] + ([uid + "@naver.com"] if "@" not in uid else [])
    cals = None
    for i, login in enumerate(ids):
        auth = "Basic " + base64.b64encode(f"{login}:{pw}".encode("utf-8")).decode("ascii")
        try:
            cals = find_calendars(auth)
            break
        except AuthError as e:
            if i == len(ids) - 1:
                fail(f"{e}: 네이버 아이디/비밀번호를 확인하세요. 2단계 인증을 쓰면 '애플리케이션 비밀번호'를 넣어야 합니다.")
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
        import json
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
