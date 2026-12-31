param([Parameter(Mandatory=$true)][string]$Username, [switch]$InstallChromium, [switch]$CheckBrowser, [switch]$EnableAI)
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
if ($InstallChromium) {
    Invoke-Checked $python -m playwright install chromium --no-shell
} else {
    Write-Host 'Using installed Edge, Chrome or cached Chromium. No browser download.'
}
if ($CheckBrowser) {
    Invoke-Checked $python -c 'from playwright.sync_api import sync_playwright; import guided; engine = sync_playwright().start(); browser = guided.launch(engine); print(browser.version); browser.close(); engine.stop()'
    return
}
if (!(Test-Path '.\node_modules\.bin\vite.cmd')) {
    Invoke-Checked npm.cmd ci --prefer-offline
}
Invoke-Checked npm.cmd run build
if (!$env:XR_DB) { $env:XR_DB = "$env:LOCALAPPDATA\Business-X-Ray\xray.sqlite" }
$env:XR_GUIDED_USER = $Username.Trim().ToLowerInvariant()
$previousKey = $env:OPENAI_API_KEY
try {
    if ($EnableAI -and [string]::IsNullOrWhiteSpace($previousKey)) {
        $secret = Read-Host 'OpenAI API key for this session (Enter for preview only)' -AsSecureString
        if ($secret.Length -gt 0) {
            $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password.Trim()
        }
        $secret.Dispose()
    }
    if ([string]::IsNullOrWhiteSpace($env:OPENAI_API_KEY)) {
        Write-Host 'Preview only. Restart with -EnableAI to enter your API key.'
    } else {
        Write-Host 'API key configured. AI requests require confirmation in Smart Scan.'
    }
    Write-Host "Guided mode for $env:XR_GUIDED_USER at http://127.0.0.1:8000"
    & $python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
} finally {
    $env:OPENAI_API_KEY = $previousKey
}
