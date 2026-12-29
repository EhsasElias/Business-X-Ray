param([Parameter(Mandatory=$true)][string]$Username)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Create the Python virtual environment first.' }
function Invoke-Checked {
    $program = $args[0]
    $arguments = $args[1..($args.Length-1)]
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Setup failed. Check the preceding command.' }
}
Invoke-Checked $python -m pip install -r requirements.txt 'playwright>=1.55,<2'
Invoke-Checked $python -m playwright install chromium
Invoke-Checked npm.cmd ci
Invoke-Checked npm.cmd run build
if (!$env:XR_DB) { $env:XR_DB = "$env:LOCALAPPDATA\Business-X-Ray\xray.sqlite" }
$env:XR_GUIDED_USER = $Username.Trim().ToLowerInvariant()
& $python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
