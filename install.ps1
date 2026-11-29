# One-time setup for job-apply-kit on Windows. Safe to re-run.
#   cd $HOME\job-apply-kit
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
# Works in Windows PowerShell 5.1 (built into Windows 10/11) and PowerShell 7. Plain ASCII on purpose.

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$env:PYTHONUTF8 = '1'

$KIT = $PSScriptRoot
if (-not $KIT) { $KIT = (Get-Location).Path }
Set-Location $KIT
$KitFwd = $KIT -replace '\\', '/'

function Ok($m)   { Write-Host '  OK   ' -ForegroundColor Green -NoNewline; Write-Host $m }
function Todo($m) { Write-Host '  TODO ' -ForegroundColor Yellow -NoNewline; Write-Host $m }
function Bad($m)  { Write-Host '  FAIL ' -ForegroundColor Red -NoNewline; Write-Host $m }

Write-Host "job-apply-kit setup ($KIT)"

# 1. Python 3.9+ from python.org (or winget). The Microsoft Store "python3" stub doesn't count.
$Py = $null
$PyName = ''
foreach ($candText in @('py -3', 'python', 'python3')) {
    $cand = @($candText.Split(' '))
    $exe = $cand[0]
    $rest = @()
    if ($cand.Count -gt 1) { $rest = @($cand[1..($cand.Count - 1)]) }
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $ver = ''
    # stdin from $null: a launcher with no Python installed asks "install now?"; that must not hang the script
    try { $ver = ($null | & $exe @rest -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null | Out-String).Trim() } catch { $ver = '' }
    if ($LASTEXITCODE -ne 0 -or $ver -notmatch '^\d+\.\d+\.\d+$') { continue }
    $parts = $ver.Split('.')
    if ([int]$parts[0] -gt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 9)) {
        $Py = $cand
        $PyName = ($cand -join ' ')
        Ok "Python $ver (command: $PyName)"
        break
    }
}
if (-not $Py) {
    Bad 'Python 3.9+ not found. Install it, then open a NEW PowerShell window and re-run this script:'
    Write-Host '         winget install -e --id Python.Python.3.12'
    Write-Host '         (or the "Python install manager" from https://www.python.org/downloads/, then: py install 3.12)'
    Write-Host '         If Hermes is open, quit it fully and reopen it afterwards so it sees Python.'
    exit 1
}
$PyExe = $Py[0]
$PyArgs = @()
if ($Py.Count -gt 1) { $PyArgs = @($Py[1..($Py.Count - 1)]) }
function RunPy { param([Parameter(ValueFromRemainingArguments = $true)] $a) & $PyExe @PyArgs @a }

# 2. Folders + your private profile files (all git-ignored)
foreach ($d in @('state', 'tracker', 'profile')) { New-Item -ItemType Directory -Force -Path (Join-Path $KIT $d) | Out-Null }
if (-not (Test-Path 'profile\profile.jsonc')) {
    Copy-Item 'profile\profile.example.jsonc' 'profile\profile.jsonc'
    Todo 'created profile\profile.jsonc from the template: fill it in (or ask Hermes to, see GUIDE-windows.md step 5)'
} else {
    Ok 'profile\profile.jsonc exists'
}
if (-not (Test-Path 'profile\reference.txt')) {
    Copy-Item 'profile\reference.example.txt' 'profile\reference.txt'
    Todo 'created profile\reference.txt: fill it in for essays'
}

# 3. Rule tests (fictional people, no network)
foreach ($t in @(@('applyq/test_rules.py', 'answer-rule tests'), @('applyq/test_platform.py', 'Windows plumbing tests'))) {
    $testOut = (RunPy $t[0] 2>&1 | Out-String)
    if ($LASTEXITCODE -eq 0) {
        Ok ($t[1] + ': ' + ($testOut.Trim() -split "`n")[-1].Trim())
    } else {
        Bad ($t[1] + ' failed:')
        Write-Host $testOut
    }
}

# 4. Hermes: load the skill from this folder; make sure commands run on this PC (not in a sandbox)
$Hermes = $null
$hc = Get-Command hermes -ErrorAction SilentlyContinue
if ($hc) { $Hermes = $hc.Source }
elseif ($env:LOCALAPPDATA) {
    foreach ($p in @('hermes\bin\hermes.exe', 'hermes\bin\hermes.cmd')) {
        $full = Join-Path $env:LOCALAPPDATA $p
        if (Test-Path $full) { $Hermes = $full; break }
    }
}
if ($Hermes) {
    Ok "hermes found at $Hermes"
    $cur = (& $Hermes config get skills.external_dirs 2>$null | Out-String)
    $want = "$KitFwd/skills"
    if ($cur -match [regex]::Escape($want) -or $cur -match [regex]::Escape("$KIT\skills")) {
        Ok 'skill already linked (skills.external_dirs)'
    } else {
        $dirs = @()
        foreach ($line in ($cur -split "`r?`n")) {
            if ($line -match '^\s*-\s*(.+?)\s*$') { $dirs += $Matches[1] }
        }
        $dirs += $want
        # YAML list with single-quoted items: survives PowerShell 5.1's handling of double quotes
        $yaml = '[' + (($dirs | ForEach-Object { "'" + ($_ -replace "'", "''") + "'" }) -join ', ') + ']'
        & $Hermes config set skills.external_dirs $yaml 2>$null | Out-Null
        $after = (& $Hermes config get skills.external_dirs 2>$null | Out-String)
        if ($after -match [regex]::Escape($want)) {
            Ok "skill linked: skills.external_dirs += $want (git pull updates it)"
        } else {
            $skillsHome = Join-Path $env:LOCALAPPDATA 'hermes\skills'
            Todo "could not set skills.external_dirs; copy the skill instead:  Copy-Item -Recurse '$KIT\skills\job-apply-kit' '$skillsHome\'"
        }
    }
    $backend = ((& $Hermes config get terminal.backend 2>$null | Out-String).Trim() -split "`r?`n")[-1].Trim()
    if ($backend -eq '' -or $backend -match 'local') {
        Ok 'terminal backend is local (the agent can drive Chrome)'
    } else {
        Todo "terminal backend is '$backend': the Chrome filler needs commands to run on this PC. Run: hermes config set terminal.backend local"
    }
} else {
    Todo 'Hermes not installed yet (GUIDE-windows.md step 2). Re-run this script afterwards.'
}

# 5. Chrome + the "Chrome (Job Apply)" desktop shortcut
$Chrome = $null
foreach ($base in @($env:ProgramW6432, $env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
    if (-not $base) { continue }
    $c = Join-Path $base 'Google\Chrome\Application\chrome.exe'
    if (Test-Path $c) { $Chrome = $c; break }
}
if (-not $Chrome) {
    foreach ($base in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
        if (-not $base) { continue }
        $c = Join-Path $base 'Microsoft\Edge\Application\msedge.exe'
        if (Test-Path $c) { $Chrome = $c; break }
    }
    if ($Chrome) { Todo "Google Chrome not found; using Microsoft Edge ($Chrome). Chrome is what I tested: https://www.google.com/chrome/" }
}
if ($Chrome) {
    if ($Chrome -like '*chrome.exe') { Ok "Google Chrome installed ($Chrome)" }
    $prof = Join-Path $env:LOCALAPPDATA 'job-apply-kit\chrome-profile'
    New-Item -ItemType Directory -Force -Path $prof | Out-Null
    $port = 9339
    if ($env:JAK_CDP_PORT) { $port = [int]$env:JAK_CDP_PORT }
    try {
        $desk = [Environment]::GetFolderPath('Desktop')
        $lnk = Join-Path $desk 'Chrome (Job Apply).lnk'
        $ws = New-Object -ComObject WScript.Shell
        $sc = $ws.CreateShortcut($lnk)
        $sc.TargetPath = $Chrome
        $sc.Arguments = "--remote-debugging-port=$port --user-data-dir=`"$prof`" --no-first-run --no-default-browser-check"
        $sc.WorkingDirectory = Split-Path -Parent $Chrome
        $sc.IconLocation = "$Chrome,0"
        $sc.Description = 'Chrome for job-apply-kit (its own profile; the agent fills forms here, you click Submit)'
        $sc.Save()
        Ok "desktop shortcut: $lnk"
    } catch {
        Todo "could not create the desktop shortcut ($($_.Exception.Message)); use: $PyName applyq/chrome.py launch"
    }
    Todo 'open "Chrome (Job Apply)" from your desktop once and sign in to Google there (see GUIDE-windows.md step 4)'
} else {
    Bad 'Google Chrome not found (the filler drives Chrome): https://www.google.com/chrome/'
}

# 6. Profile check
Write-Host ''
RunPy 'applyq/candidate.py'
Write-Host ''
Write-Host "Python command for this PC: $PyName   (use it wherever the guide says py)"
Write-Host 'Next: open GUIDE-windows.md, step 4 "The Job Apply Chrome".'
