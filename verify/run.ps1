# iolin, in one line:  & ([scriptblock]::Create((irm https://io-threads.com/verify/run.ps1))) [iolin args]
# Downloads the iolin CLI kit into ~\iolin (refreshed each run, 69 KB) and runs it from where you are.
# No args: check every signed sample offline and open the result page.
$ErrorActionPreference = "Stop"
$base = if ($env:IOLIN_BASE) { $env:IOLIN_BASE } else { "https://io-threads.com/verify" }
$dir = Join-Path $HOME "iolin"
$py = (Get-Command python3, python, py -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $py) { Write-Host "iolin needs Python 3: https://www.python.org/downloads/"; exit 2 }
New-Item -ItemType Directory -Force $dir | Out-Null
$zip = Join-Path $dir "kit.zip"
Invoke-WebRequest "$base/iolin-verify-kit.zip" -OutFile $zip -UseBasicParsing
$kit = Join-Path $dir "iolin-verify-kit"
if (Test-Path $kit) { Remove-Item -Recurse -Force $kit }
Expand-Archive $zip $dir -Force
Remove-Item $zip
$a = if ($args.Count -eq 0) { @("--open") } else { $args }
& $py (Join-Path $kit "iolin.py") @a
exit $LASTEXITCODE
