# 네이버 아이디·애플리케이션 비밀번호 입력 창 (「네이버 연결.cmd」를 두 번 누르면 열림)
# 비밀번호는 이 PC 의 지금 윈도우 계정으로만 풀 수 있게 암호화(DPAPI)해 사용자 폴더에 둡니다.
# 「매시간 자동 갱신 켜기」를 누를 때만, 비공개 저장소의 암호화된 비밀 칸(GitHub Secrets)에도 넣습니다.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
# 표준입력 맨 앞에 BOM 이 붙으면 gh 가 JSON 을 못 읽고(HTTP 400) 비밀번호도 깨지므로, BOM 없는 UTF-8 로 보냄
try { [Console]::InputEncoding = New-Object System.Text.UTF8Encoding $false } catch {}
$store = Join-Path $HOME ".naver-caldav.xml"
$script = Join-Path $PSScriptRoot "scripts\naver_caldav.py"
$dataRepo = "family-data"

function Invoke-Tool([string]$exe, [string]$arguments, [hashtable]$vars, [string]$stdin) {
  $i = New-Object System.Diagnostics.ProcessStartInfo
  $i.FileName = $exe; $i.Arguments = $arguments; $i.UseShellExecute = $false; $i.CreateNoWindow = $true
  $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true; $i.RedirectStandardInput = $true
  $i.StandardOutputEncoding = [Text.Encoding]::UTF8; $i.StandardErrorEncoding = [Text.Encoding]::UTF8
  if ($vars) { foreach ($k in $vars.Keys) { $i.EnvironmentVariables[$k] = $vars[$k] } }
  try { $p = [System.Diagnostics.Process]::Start($i) }
  catch { return @{ code = 1; out = ""; err = "$exe 을(를) 찾지 못했습니다. 설치되어 있는지 확인해 주세요." } }
  $e = $p.StandardError.ReadToEndAsync()
  if ($stdin) { $p.StandardInput.Write($stdin) }
  $p.StandardInput.Close()
  $o = $p.StandardOutput.ReadToEnd(); $p.WaitForExit()
  return @{ code = $p.ExitCode; out = $o.Trim(); err = $e.Result.Trim() }
}
function Get-NaverEnv {
  if (-not (Test-Path $store)) { return $null }
  try { $c = Import-Clixml $store } catch { return $null }
  return @{ NAVER_CALDAV_USER = $c.UserName; NAVER_APP_PASSWORD = $c.GetNetworkCredential().Password; PYTHONIOENCODING = "utf-8" }
}

$f = New-Object System.Windows.Forms.Form
$f.Text = "네이버 캘린더 연결"; $f.ClientSize = "460,514"; $f.StartPosition = "CenterScreen"
$f.FormBorderStyle = "FixedDialog"; $f.MaximizeBox = $false; $f.BackColor = "White"
$f.Font = New-Object System.Drawing.Font("맑은 고딕", 10); $f.AutoScaleMode = "Dpi"
function Add-Item($type, $text, $x, $y, $w, $h) {
  $c = New-Object "System.Windows.Forms.$type"; $c.Text = $text; $c.SetBounds($x, $y, $w, $h); $f.Controls.Add($c); return $c
}
$null = Add-Item Label "네이버 아이디 (@naver.com 제외)" 24 20 410 22
$tId = Add-Item TextBox "" 24 44 412 28
$null = Add-Item Label "애플리케이션 비밀번호 (네이버 로그인 비밀번호 아님)" 24 84 410 22
$tPw = Add-Item TextBox "" 24 108 412 28; $tPw.UseSystemPasswordChar = $true
$lnk = Add-Item LinkLabel "비밀번호 만들기: 네이버 내정보 → 보안설정 → 2단계 인증" 24 142 412 22
$bSave = Add-Item Button "1. 저장하고 연결 확인" 24 176 412 38
$bUp = Add-Item Button "2. 네이버 일정을 사이트에 올리기" 24 220 412 38
$bAuto = Add-Item Button "3. 매시간 자동 갱신 켜기" 24 264 412 38
$bSite = Add-Item Button "4. 사이트 열기" 24 308 412 38
$tOut = Add-Item TextBox "" 24 358 412 104; $tOut.Multiline = $true; $tOut.ReadOnly = $true; $tOut.ScrollBars = "Vertical"; $tOut.BackColor = "White"
$bDel = Add-Item LinkLabel "비밀번호 지우고 자동 갱신 끄기" 24 474 300 22
foreach ($b in $bSave, $bUp, $bAuto, $bSite) { $b.FlatStyle = "Flat"; $b.BackColor = "#eef6fd"; $b.FlatAppearance.BorderColor = "#b9d8f0" }
$f.AcceptButton = $bSave

function Show-Text([string]$t) { $tOut.Text = $t -replace "\r?\n", "`r`n"; $tOut.Refresh() }
function Set-Busy([bool]$on) { $f.UseWaitCursor = $on; foreach ($b in $bSave, $bUp, $bAuto, $bSite) { $b.Enabled = -not $on }; $f.Refresh() }

function Get-DataRepo {   # 비공개로 확인된 데이터 저장소 이름, 아니면 안내 후 $null
  $u = Invoke-Tool "gh" "api user -q .login"
  if ($u.code -ne 0) { Show-Text ("GitHub 로그인을 확인하지 못했습니다.`n" + $u.err); return $null }
  $repo = $u.out + "/" + $dataRepo
  if ((Invoke-Tool "gh" "api repos/$repo -q .private").out -ne "true") { Show-Text "$repo 저장소가 비공개인지 확인되지 않아 멈췄습니다."; return $null }
  return $repo
}

$lnk.Add_LinkClicked({ Start-Process "https://nid.naver.com/user2/help/myInfoV2?m=viewSecurity" })
$bSite.Add_Click({
  $u = Invoke-Tool "gh" "api user -q .login"
  if ($u.code -ne 0) { Show-Text ("GitHub 로그인을 확인하지 못했습니다.`n" + $u.err); return }
  Start-Process ("https://" + $u.out + ".github.io/family-calendar/#cal")
})
$bDel.Add_LinkClicked({
  if (Test-Path $store) { Remove-Item $store }; $tPw.Text = ""
  $repo = Get-DataRepo; if (-not $repo) { $tOut.AppendText("`r`n이 PC의 비밀번호만 지웠습니다. GitHub 쪽은 확인하지 못했습니다."); return }
  $names = Invoke-Tool "gh" "api repos/$repo/actions/secrets --jq .secrets[].name"
  $bad = $names.code -ne 0
  foreach ($n in "NAVER_PW", "NAVER_ID") { if ($names.out -match "(?m)^$n\s*$") { if ((Invoke-Tool "gh" "secret delete $n -R $repo").code -ne 0) { $bad = $true } } }
  if ($bad) { Show-Text "이 PC의 비밀번호는 지웠지만 GitHub의 비밀번호는 지우지 못했습니다. 저장소 Settings → Secrets 에서 지워 주세요." }
  else { Show-Text "이 PC와 GitHub의 비밀번호를 지웠습니다. 자동 갱신도 멈춥니다." }
})
$bSave.Add_Click({
  $id = $tId.Text.Trim() -replace "@naver\.com$", ""
  if (-not $id -or -not $tPw.Text) { Show-Text "아이디와 애플리케이션 비밀번호를 모두 넣어 주세요."; return }
  Set-Busy $true; Show-Text "네이버에 연결하는 중…"
  try {
    $vars = @{ NAVER_CALDAV_USER = $id; NAVER_APP_PASSWORD = $tPw.Text; PYTHONIOENCODING = "utf-8" }
    $r = Invoke-Tool "python" "`"$script`" calendars" $vars
    if ($r.code -eq 0) {   # 연결에 성공했을 때만 저장
      New-Object System.Management.Automation.PSCredential($id, (ConvertTo-SecureString $tPw.Text -AsPlainText -Force)) | Export-Clixml -Path $store
      $tPw.Text = ""
      $names = ($r.out -split "\r?\n" | ForEach-Object { ($_ -split "`t")[0] }) -join "`n"
      Show-Text ("✅ 연결됐습니다. 비밀번호를 암호화해 저장했습니다.`n" + $names + "`n`n이제 2번 버튼을 누르세요.")
    } else { Show-Text ("연결하지 못해 저장하지 않았습니다.`n" + $r.err) }
  } finally { Set-Busy $false }
})
$bUp.Add_Click({
  $vars = Get-NaverEnv
  if (-not $vars) { Show-Text "먼저 1번에서 아이디와 비밀번호를 저장해 주세요."; return }
  Set-Busy $true; Show-Text "네이버 일정을 읽는 중… (일정이 많으면 몇 분 걸릴 수 있습니다)"
  $tmp = Join-Path $env:TEMP ("naver-" + [guid]::NewGuid().ToString("N") + ".ics")
  try {
    $r = Invoke-Tool "python" "`"$script`" `"$tmp`"" $vars
    if ($r.code -ne 0) { Show-Text ("네이버 일정을 읽지 못했습니다.`n" + $r.err); return }
    Show-Text "비공개 저장소에 올리는 중…"
    $repo = Get-DataRepo; if (-not $repo) { return }
    $old = Invoke-Tool "gh" "api repos/$repo/contents/naver.ics -q .sha"
    $body = @{ message = "네이버 일정 갱신"; content = [Convert]::ToBase64String([IO.File]::ReadAllBytes($tmp)) }
    if ($old.code -eq 0 -and $old.out) { $body.sha = $old.out }
    $json = $body | ConvertTo-Json -Compress
    $json = [regex]::Replace($json, "[^\x00-\x7F]", { param($m) "\u{0:x4}" -f [int][char]$m.Value })
    $put = Invoke-Tool "gh" "api -X PUT repos/$repo/contents/naver.ics --input - --silent" $null $json
    if ($put.code -ne 0) { Show-Text ("GitHub에 올리지 못했습니다.`n" + $put.err); return }
    $last = ($r.out -split "\r?\n")[-1]
    $n = [regex]::Match($last, "\d+").Value
    Show-Text ("✅ 네이버 일정 " + $n + "개를 올렸습니다 (한 달 전 ~ 약 200일 뒤).`n`n4번으로 사이트를 열고 ⚙️ 설정 → GitHub 동기화에 토큰을 한 번 넣으면 달력에 보입니다. 이미 넣었다면 「지금 새로 가져오기」를 누르세요.")
  } finally { if (Test-Path $tmp) { Remove-Item $tmp }; Set-Busy $false }
})
$bAuto.Add_Click({
  $vars = Get-NaverEnv
  if (-not $vars) { Show-Text "먼저 1번에서 아이디와 비밀번호를 저장해 주세요."; return }
  Set-Busy $true; Show-Text "자동 갱신을 켜는 중…"
  try {
    $repo = Get-DataRepo; if (-not $repo) { return }
    foreach ($s in @("NAVER_ID", $vars.NAVER_CALDAV_USER), @("NAVER_PW", $vars.NAVER_APP_PASSWORD)) {
      $r = Invoke-Tool "gh" "secret set $($s[0]) -R $repo" $null $s[1]   # 값은 명령줄이 아니라 표준입력으로 전달
      if ($r.code -ne 0) { Show-Text ("GitHub에 저장하지 못했습니다.`n" + $r.err); return }
    }
    $since = [DateTime]::UtcNow.AddSeconds(-20).ToString("yyyy-MM-ddTHH:mm:ssZ")
    $r = Invoke-Tool "gh" "workflow run naver-sync.yml -R $repo"
    if ($r.code -ne 0) { Show-Text ("비밀번호는 저장했지만 첫 실행을 시작하지 못했습니다.`n" + $r.err); return }
    Show-Text "첫 갱신을 확인하는 중… (1~2분)"
    $state = ""
    for ($k = 0; $k -lt 36 -and $state -notmatch "^completed"; $k++) {
      for ($w = 0; $w -lt 25; $w++) { Start-Sleep -Milliseconds 200; [System.Windows.Forms.Application]::DoEvents() }
      $run = Invoke-Tool "gh" "run list -R $repo -w naver-sync.yml -e workflow_dispatch --created `">=$since`" -L 1 --json status,conclusion"
      if ($run.code -eq 0 -and $run.out) { $one = @($run.out | ConvertFrom-Json)[0]; if ($one) { $state = $one.status + " " + $one.conclusion } }
    }
    if ($state -match "success") { Show-Text "✅ 자동 갱신을 켰습니다. 매시간 한 번 네이버 일정을 가져옵니다.`n이제 PC를 꺼도 갱신됩니다." }
    elseif ($state -match "^completed") { Show-Text "비밀번호는 저장했지만 첫 갱신이 실패했습니다. GitHub의 $repo → Actions 에서 빨간 표시를 눌러 원인을 확인해 주세요." }
    else { Show-Text "켜 두었습니다. 첫 갱신이 아직 끝나지 않았으니 잠시 뒤 사이트에서 확인해 주세요." }
  } finally { Set-Busy $false }
})
if (Test-Path $store) { try { $tId.Text = (Import-Clixml $store).UserName; Show-Text "저장된 아이디가 있습니다. 바로 2번을 눌러도 됩니다." } catch {} }
[void]$f.ShowDialog()
