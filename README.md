# 우리 가족 캘린더

휴대폰에서 쓰기 좋게 만든 가족 일정 관리 웹페이지입니다. 서버 없이 HTML 파일 하나로 동작하고, GitHub Pages에 올리면 휴대폰 홈 화면에 앱처럼 추가해 쓸 수 있습니다.

## 주요 기능

| 탭 | 내용 |
|---|---|
| 🏠 홈 | **말하듯 추가**, 오늘 한눈에(다음 일정·날씨·할 일·장보기·기념일·급식), 육아·생활 바로가기, 실시간 날씨, 아이 옷차림 추천, 미세먼지, 외출 준비물, **오늘·내일 아이 스케줄**(지금/다음 표시), 2주 일정 |
| 📅 달력 | 월간 달력(밀어서 달 넘기기), 공휴일, 날씨 아이콘, 구성원별 보기 |
| 🗓️ 시간표 | 학교·유치원·어린이집·방과후·학원 **주간 시간표**, 등·하원 담당/셔틀, 시작일·종료일 |
| 💞 함께 | 할 일, 장보기, **부부**(쪽지·둘 다 비는 시간·하고 싶은 것), 가정통신문, 기념일, 일기 |
| ⚙️ 설정 | 가족 구성원, 날씨 지역, 구글·네이버 연동, GitHub 동기화, 백업 |

- **공휴일**과 **🏖️ 방학·휴원** 일정이 있는 날은 시간표가 자동으로 빠집니다.
- 유치원은 *종료일 2027-02-26*, 초등학교는 *시작일 2027-03-02*처럼 넣으면 입학 전후로 시간표가 저절로 바뀝니다.
- 날씨: [Open-Meteo](https://open-meteo.com) (API 키 필요 없음), 공휴일: [Nager.Date](https://date.nager.at)

### v3에서 더해진 것 (2026-12-22)

- **말하듯 추가**: `내일 오후 3시 첫째 치과`, `매주 화목 4시~5시 태권도`, `1/3~1/5 부산 여행 @해운대`처럼 쓰면 날짜·시간·반복·사람·장소를 알아듣고, 저장 전에 결과와 겹치는 일정을 보여 줍니다. 여러 줄을 붙여넣으면 한 번에 여러 개가 들어갑니다.
- **일정 댓글·쪽지**: 설정 맨 위 「이 기기는 누가 쓰나요?」에서 이름을 고르세요. 서로 보려면 아래 2번 GitHub 동기화가 필요합니다.
- **학교 급식·학사일정**: 설정 → 가족 구성원 → 아이 → 「학교 연결」에서 학교를 찾으면 [나이스 교육정보 개방포털](https://open.neis.go.kr)에서 자동으로 받습니다(초·중·고만, 키 없음). 학교 쉬는 날에는 종류가 「학교」인 수업만 시간표에서 빠집니다.
- **PC 단축키**: `N` 새 일정, `/` 검색, 달력에서 `T` 오늘, `←` `→` 이전·다음.
- 웹 주소로 열면 인터넷이 끊겨도 앱이 열립니다(`sw.js`).

### 시간표 조율 (`planner.html`, 2026-12-24)

시간표 탭 → **🧩 방과후·학원 시간 조율하기**. 방과후 후보와 학원 시간을 겹치는 분까지 보면서 맞춰 보는 화면입니다.

1. **가족 캘린더에서 가져오기**(또는 「일정 추가·관리」)로 실제 수업을 넣습니다. 처음 보이는 것은 예시입니다.
2. 이동 가능 일정을 누르면 요일별로 시간을 옮깁니다. 바꾸는 동안 시간표와 겹침이 바로 다시 계산되고, 「적용」을 눌러야 저장됩니다. 「가까운 빈 시간으로」는 같은 길이로 안 겹치는 가장 가까운 시간을 찾습니다.
3. 후보를 고릅니다. 초록 = 안 겹침, 주황 = 1~10분, 빨강 = 11분 이상 겹침.
4. **가족 캘린더에 반영**을 누르면 새로·바꾸기·빼기 목록을 확인한 뒤 시간표에 들어갑니다(되돌리기 가능).

- 아이가 둘 이상이면 위쪽에서 아이를 고릅니다. 다른 아이의 일정과는 겹침을 계산하지 않습니다.
- 저장: `prog_{id}`, `slot_{id}_{mon~fri}`, `show_old`, 직접 고친 일정은 `item_{id}`. GitHub 동기화를 켜면 `show_old`를 뺀 나머지가 가족 데이터에 함께 저장되어 다른 휴대폰에도 갑니다(가족 캘린더를 열 때).
- `planner.html` 맨 위 데이터에 실제 이름·전화번호를 적으면 공개 저장소에 올라갑니다. 앱 안에서 넣으세요.

> 휴대폰 여러 대에서 쓸 때는 **모든 기기를 최신 버전으로 맞춘 뒤** 동기화하세요. 예전 버전이 저장하면 쪽지·장보기·댓글·시간표 조율 내용이 데이터 파일에서 빠집니다.

## 파일 구성

```
index.html              앱 전체
planner.html            시간표 조율 화면 (index.html과 같이 올리기)
sw.js                   인터넷이 끊겨도 앱이 열리게 하는 파일 (index.html과 같이 올리기)
family-config.js        우리 가족 이름·생일 (개인정보, .gitignore로 제외)
family-config.example.js  위 파일의 예시
assets/family.jpg       대표 가족사진 (개인정보, .gitignore로 제외)
assets/icon-*.png       홈 화면 아이콘
apps-script/Code.gs     구글 일정 자동 가져오기 (Apps Script에 붙여넣기)
naver-sync/             네이버 일정 자동 가져오기 (데이터 저장소에 넣는 Actions)
manifest.webmanifest    "홈 화면에 추가"용 설정
```

## ⚠️ 먼저 정할 것: 공개 저장소 vs 비공개 저장소

GitHub Pages(무료)는 **공개 저장소**에서만 동작하고, 공개 저장소의 파일은 누구나 볼 수 있습니다.
아이 이름·생일·학원 시간·사진은 **공개 저장소에 올리지 마세요.** 그래서 이렇게 나눴습니다.

- **앱(index.html 등)** → 공개 저장소 `family-calendar` (Pages로 공개)
- **가족 데이터(일정·시간표)** → **비공개** 저장소 `family-data` (앱이 토큰으로 읽고 씀)
- `family-config.js`, `assets/family.jpg` → .gitignore 로 올라가지 않음. 사진은 앱의 📷 버튼으로 각 휴대폰에 넣으면 됩니다.

## 1. GitHub Pages로 올리기

```powershell
cd <이 폴더>
git init -b main
git add .
git commit -m "가족 캘린더"
```

GitHub에서 새 공개 저장소 `family-calendar`를 만든 뒤:

```powershell
git remote add origin https://github.com/<아이디>/family-calendar.git
git push -u origin main
```

저장소 → **Settings → Pages → Branch: main / (root) → Save**. 1~2분 뒤 `https://<아이디>.github.io/family-calendar/` 에서 열립니다.

휴대폰에서 그 주소를 열고 **공유 → 홈 화면에 추가**(아이폰 사파리) / **⋮ → 홈 화면에 추가**(안드로이드 크롬)를 누르면 앱처럼 쓸 수 있습니다.

## 2. 엄마·아빠 휴대폰 같이 쓰기 (GitHub 동기화)

설정하지 않으면 데이터는 각 휴대폰에만 저장됩니다.

1. GitHub에서 **비공개(Private)** 저장소 `family-data`를 만듭니다 (README 체크해서 빈 저장소가 아니게).
2. GitHub → Settings → Developer settings → **Fine-grained personal access tokens → Generate new token**
   - Repository access: **Only select repositories → family-data**
   - Permissions → Repository permissions → **Contents: Read and write**
   - 만료일은 1년 정도로
3. 각 휴대폰의 앱 **⚙️ 설정 → GitHub 동기화**에 아이디 / `family-data` / 토큰을 넣고 **저장하고 연결**.

이후 일정을 고치면 2~3초 뒤 자동 저장되고, 앱을 다시 열 때마다 다른 휴대폰의 변경을 받아옵니다. 두 휴대폰에서 동시에 고쳐도 항목 단위로 합쳐집니다.

> 토큰은 그 휴대폰 브라우저에만 저장되고 백업 파일·저장소에는 들어가지 않습니다. 토큰이 유출됐다면 GitHub에서 바로 삭제(Revoke)하세요.

## 3. 구글·네이버 캘린더로 보내기

| 방법 | 언제 |
|---|---|
| 일정/수업을 눌러 **「구글에 추가」** | 하나씩 빠르게 (휴대폰 구글 캘린더 앱으로 바로 열림) |
| 일정을 눌러 **📥 .ics** | 휴대폰 기본 캘린더, 네이버 등에 하나씩 |
| 설정 → **전체 일정 .ics 받기** | PC 구글(설정 → 가져오기) / 네이버(환경설정 → 일정 가져오기)에 한 번에 |
| 설정 → GitHub 동기화의 **구독용 .ics 경로** | 한 번 구독해 두면 계속 자동 반영 |

**구독(자동 반영)** 은 구글·네이버가 인터넷 주소에서 .ics를 주기적으로 읽어 가는 방식이라 파일이 **공개 주소**에 있어야 합니다. 비공개 `family-data` 저장소의 파일은 구글·네이버가 읽을 수 없으니, 구독을 쓰려면 별도 공개 저장소를 데이터 저장소로 쓰는 것을 감수해야 합니다(시간표가 공개됨). 개인정보를 생각하면 **.ics 파일 가져오기** 방식을 권합니다.

## 4. 구글·네이버 일정 자동 가져오기

설정해 두면 앱을 열 때마다(그리고 켜 둔 동안 10분마다) 구글·네이버 일정을 새로 받아 달력에 함께 보여 줍니다.
- 제목에 아이 이름(예: "첫째")이 있으면 그 아이 일정으로 분류합니다.
- 제목에 「방학·휴원·휴업·재량휴업·개교기념일」이 있으면 그 기간에는 시간표를 숨깁니다.
- 원래 캘린더에서 지운 일정은 앱에서도 사라집니다.
- 앱에서 「구글에 추가」로 보냈던 일정은 다시 들어와도 두 번 보이지 않습니다.
- 가져온 일정은 각 휴대폰이 직접 받으므로 GitHub 데이터 파일에는 들어가지 않습니다.

### 4-1. 구글 (Apps Script, 5분)

1. https://script.google.com → **새 프로젝트** → 기본 코드를 지우고 [`apps-script/Code.gs`](apps-script/Code.gs) 내용을 통째로 붙여넣기
2. 맨 위 `SECRET_KEY = 'CHANGE-ME'` 를 아무도 모를 긴 문자열로 바꾸기 (예: `'아무도-모를-긴-문자열'`)
3. 다른 캘린더(예: 공유받은 "첫째 학교" 캘린더)도 가져오려면 함수 목록에서 `listCalendars` 실행 → 로그에 나온 이름을 `GOOGLE_CALENDARS` 에 추가
4. 함수 목록에서 `test` 를 고르고 **▶ 실행** → 권한 검토 → 내 계정 선택 → (확인되지 않은 앱 경고 시) 고급 → 이동 → 허용. 실행 로그에 일정 개수가 나오면 성공
5. **배포 → 새 배포** → ⚙️ 유형 **웹 앱** → 실행 사용자 **나**, 액세스 권한 **모든 사용자** → 배포 → **웹 앱 URL** 복사
6. 각 휴대폰 앱 **⚙️ 설정 → 🔄 구글·네이버 일정 자동 가져오기**에 URL과 SECRET_KEY 입력 → 저장하고 가져오기

> "모든 사용자"로 배포해도 비밀 키를 모르면 일정을 볼 수 없습니다. 키가 새었다면 Code.gs 의 키를 바꾸고 **배포 관리 → 새 버전**으로 다시 배포하세요(URL은 그대로).

### 4-2. 네이버 (GitHub Actions, 10분) — 2번 「GitHub 동기화」가 먼저 설정돼 있어야 합니다

네이버 캘린더는 다른 앱이 읽어 갈 공개 주소가 없어서, 휴대폰 기본 캘린더 동기화에 쓰는 **CalDAV**로 읽습니다.
비공개 데이터 저장소(`family-data`)에서 GitHub Actions 가 **매시간** 네이버 일정을 읽어 `naver.ics` 로 저장하고, 앱이 그 파일을 읽습니다.

1. **네이버 비밀번호 준비**: 네이버 → 내정보 → 보안설정. 2단계 인증을 쓰면 **애플리케이션 비밀번호**를 하나 만듭니다(이 용도 전용으로 쓰고, 필요 없어지면 삭제).
2. `family-data` 저장소에 아래 두 파일을 같은 경로로 올립니다 (GitHub 웹: **Add file → Create new file** 에서 이름 칸에 경로를 그대로 입력 후 내용 붙여넣기)
   - `scripts/naver_caldav.py` ← [`naver-sync/scripts/naver_caldav.py`](naver-sync/scripts/naver_caldav.py)
   - `.github/workflows/naver-sync.yml` ← [`naver-sync/.github/workflows/naver-sync.yml`](naver-sync/.github/workflows/naver-sync.yml)
3. `family-data` → **Settings → Secrets and variables → Actions → New repository secret** 으로 두 개 등록
   - `NAVER_ID` : 네이버 아이디
   - `NAVER_PW` : 네이버 비밀번호 또는 애플리케이션 비밀번호
   - (선택) **Variables** 탭에 `NAVER_CALENDARS` = `내 캘린더,가족` 처럼 가져올 캘린더 이름만 (비우면 전체)
4. **Actions** 탭 → 「네이버 캘린더 가져오기」 → **Run workflow** 로 한 번 실행 → 초록 체크와 함께 `naver.ics` 파일이 생기면 성공. 빨간 ✕ 면 로그 마지막 줄에 원인이 나옵니다.
5. 앱에서 **지금 새로 가져오기**를 누르면 네이버 일정이 들어옵니다. 이후는 자동입니다. 예약 실행은 GitHub 사정으로 몇 시간씩 늦을 수 있어서, 앱을 열면 앱이 갱신을 직접 요청합니다(휴대폰마다 2시간에 한 번, 1~2분 뒤 반영).

> 비공개 저장소 Actions 는 매달 2,000분 무료이고, 매시간 실행은 약 720분입니다. 네이버 비밀번호는 GitHub Secret 에만 저장되고 화면·로그에 나오지 않습니다.

### 4-3. PC에서 네이버 일정 바로 조회하기

PowerShell 창에 직접 입력합니다. 비밀번호를 채팅이나 메모에 적지 마세요.

**창으로 하기(쉬움):** 이 폴더의 `네이버 연결.cmd`를 두 번 누르면 비밀번호 입력 칸이 나옵니다. 1번 저장·확인 → 2번 일정 올리기(비공개 `family-data`에 `naver.ics` 저장) → 4번 사이트 열기 순서로 누르세요. 2번은 누를 때만 갱신됩니다. **3번 매시간 자동 갱신 켜기**를 누르면 `family-data`의 암호화된 비밀 칸(GitHub Secrets)에 아이디와 비밀번호를 넣고, 그 뒤로는 PC가 꺼져 있어도 매시간 갱신됩니다(4-2의 두 파일이 `family-data`에 있어야 함).

**명령으로 하기:**

1. 네이버 → 내정보 → 보안설정 → 2단계 인증 → **애플리케이션 비밀번호** 만들기
2. 이 폴더에서 처음 한 번 저장 (이 PC의 내 윈도우 계정으로만 풀 수 있게 암호화되어 사용자 폴더의 `.naver-caldav.xml`에 보관)

```powershell
powershell -ExecutionPolicy Bypass -File naver-sync\naver.ps1 setup
```

3. 조회

```powershell
powershell -ExecutionPolicy Bypass -File naver-sync\naver.ps1 calendars
powershell -ExecutionPolicy Bypass -File naver-sync\naver.ps1 events --days 14
powershell -ExecutionPolicy Bypass -File naver-sync\naver.ps1 events --from 2027-01-01 --to 2027-01-31 --cal 가족 --json
```

저장한 비밀번호는 `naver.ps1 forget`으로 지웁니다. 다른 환경에서는 환경변수 `NAVER_CALDAV_USER`, `NAVER_APP_PASSWORD`를 쓰거나, `naver-sync/.env.example`을 `.env`로 복사해 채운 뒤 `python naver-sync/scripts/naver_caldav.py calendars`로 실행합니다. `.env`는 평문이지만 .gitignore로 제외됩니다. `events`에는 `python-dateutil`이 필요합니다(`python -m pip install python-dateutil`).

**연동 확인 목록**

- [ ] `calendars`에 내 캘린더와 공유받은 캘린더가 모두 나온다
- [ ] `events --days 14`의 일정 수와 시간이 네이버 화면과 같다
- [ ] 반복 일정, 한 번만 옮기거나 지운 회차가 네이버와 같다
- [ ] 종일·여러 날 일정의 마지막 날이 맞다
- [ ] 음력 생일·제사가 올해 날짜로 나온다
- [ ] `git status`에 `.env`가 보이지 않는다

`로그인이 거절됐습니다(401)`가 나오면 일반 비밀번호를 넣었거나, 다른 네이버 계정에서 만든 애플리케이션 비밀번호일 수 있습니다.

### 수동 방법 (.ics 파일)

자동 설정 없이 쓰려면 설정 → **📲 .ics 파일로 가져오기**에서 구글(설정 → 가져오기/내보내기)이나 네이버(환경설정 → 일정 내보내기)에서 받은 .ics 파일을 올리면 됩니다. 같은 파일을 다시 올리면 중복 없이 갱신됩니다.
자동 가져오기를 켰다면, 예전에 수동으로 넣은 일정은 「가져온 일정 지우기」로 지워 중복을 없애세요.

## 고쳐 쓰기

- 아이 옷차림 기준 온도: `index.html`의 `kidOutfit()` 함수
- 기본 가족 정보·지역: `family-config.js`
- 수업 종류·일정 종류 아이콘: `index.html`의 `TYPES`, `CATS`
