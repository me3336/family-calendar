# 네이버 캘린더 조회 (비밀번호를 화면·명령 기록·파일에 평문으로 남기지 않는 실행 도우미)
#   .\naver.ps1 setup                 처음 한 번: 아이디·애플리케이션 비밀번호 저장
#   .\naver.ps1 calendars
#   .\naver.ps1 events --days 14 --cal 가족
#   .\naver.ps1 forget                저장한 비밀번호 지우기
# 비밀번호는 이 PC 의 지금 윈도우 계정으로만 풀 수 있게 암호화해(DPAPI) 저장소 밖 사용자 폴더에 둡니다.
$store = Join-Path $HOME ".naver-caldav.xml"
$rest = @($args)

if ($rest.Count -gt 0 -and $rest[0] -eq "setup") {
  $id = (Read-Host "네이버 아이디 (@naver.com 제외)").Trim() -replace "@naver\.com$", ""
  $pw = Read-Host "애플리케이션 비밀번호 (화면에 안 보임)" -AsSecureString
  if (-not $id -or $pw.Length -eq 0) { Write-Host "아이디와 비밀번호를 모두 넣어 주세요."; exit 1 }
  New-Object System.Management.Automation.PSCredential($id, $pw) | Export-Clixml -Path $store
  Write-Host "저장했습니다. 접속을 확인합니다."
  $rest = @("calendars")
}
elseif ($rest.Count -gt 0 -and $rest[0] -eq "forget") {
  if (Test-Path $store) { Remove-Item $store }
  Write-Host "저장한 비밀번호를 지웠습니다."
  exit 0
}

$old = $env:NAVER_CALDAV_USER, $env:NAVER_APP_PASSWORD, $env:PYTHONIOENCODING
$code = 1
try {
  if (Test-Path $store) {
    $c = Import-Clixml $store
    $env:NAVER_CALDAV_USER = $c.UserName
    $env:NAVER_APP_PASSWORD = $c.GetNetworkCredential().Password
  }
  $env:PYTHONIOENCODING = "utf-8"
  try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
  & python (Join-Path $PSScriptRoot "scripts\naver_caldav.py") @rest
  $code = $LASTEXITCODE
}
finally {   # 끝나면 이 창의 환경변수에서도 비밀번호를 되돌림
  $env:NAVER_CALDAV_USER, $env:NAVER_APP_PASSWORD, $env:PYTHONIOENCODING = $old
}
exit $code
