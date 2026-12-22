# 네이버 CalDAV 접속 시험: 이 PC에서만 실행하고, 아이디·비밀번호는 어디에도 저장하지 않습니다.
$py = (Get-Command python).Source
$out = Join-Path $env:TEMP "naver-test.ics"
$env:NAVER_ID = Read-Host "네이버 아이디"
$sec = Read-Host "애플리케이션 비밀번호(화면에 안 보임)" -AsSecureString
$env:NAVER_PW = [System.Net.NetworkCredential]::new("", $sec).Password
try { & $py (Join-Path $PSScriptRoot "scripts\naver_caldav.py") $out }
finally {
  Remove-Item Env:NAVER_ID, Env:NAVER_PW -ErrorAction SilentlyContinue
  Remove-Item $out -ErrorAction SilentlyContinue   # 일정 내용은 남기지 않음
}
