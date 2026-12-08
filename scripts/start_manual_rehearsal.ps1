param(
    [Parameter(Mandatory=$true)][string]$DatabasePath,
    [int]$BackendPort = 18140,
    [int]$FrontendPort = 18740,
    [switch]$DisableAI,
    [switch]$Curriculum
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$vitePath = Join-Path $projectRoot 'frontend_web\node_modules\vite\bin\vite.js'
$databasePath = [System.IO.Path]::GetFullPath($DatabasePath)
$children = @()
$savedEnvironment = @{}
$environmentNames = @('DATABASE_URL', 'JWT_SECRET_KEY', 'GROQ_API_KEY', 'GROQ_MODEL',
    'CATALOG_ADMIN_API_KEY', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE',
    'API_PROXY_TARGET', 'VITE_LEGACY_APP_URL')
foreach ($name in $environmentNames) {
    $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

try {
    if (!(Test-Path -LiteralPath $pythonPath)) { throw 'Project Python environment is missing.' }
    if (!(Test-Path -LiteralPath $vitePath)) { throw 'Run npm --prefix frontend_web ci first.' }
    $nodePath = (Get-Command node -ErrorAction Stop).Source
    if ($BackendPort -lt 1024 -or $BackendPort -gt 65535 -or
        $FrontendPort -lt 1024 -or $FrontendPort -gt 65535 -or $BackendPort -eq $FrontendPort) {
        throw 'Choose two distinct ports between 1024 and 65535.'
    }
    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    foreach ($port in @($BackendPort, $FrontendPort)) {
        if ($listeners | Where-Object { $_.Port -eq $port }) {
            throw "Port $port is occupied. Choose other ports using -BackendPort and -FrontendPort."
        }
    }
    Push-Location $projectRoot
    try {
        $validationArguments = @('-m', 'scripts.validate_demo_database', '--database', $databasePath)
        if ($Curriculum) { $validationArguments += '--curriculum' }
        & $pythonPath @validationArguments
        if ($LASTEXITCODE -ne 0) { throw 'Rehearsal refused. Choose a valid curated database; creation and loading must be run explicitly.' }
        $env:DATABASE_URL = 'sqlite:///' + $databasePath.Replace('\', '/')
        $env:JWT_SECRET_KEY = & $pythonPath -c 'import secrets; print(secrets.token_urlsafe(48))'
        if ($LASTEXITCODE -ne 0) { throw 'Could not generate session configuration.' }
        if ($DisableAI) {
            # Explicit empty values override .env for offline regression checks.
            [Environment]::SetEnvironmentVariable('GROQ_API_KEY', '', 'Process')
            [Environment]::SetEnvironmentVariable('GROQ_MODEL', '', 'Process')
        } else {
            # Let backend settings read .env when no nonempty terminal override exists.
            foreach ($name in @('GROQ_API_KEY', 'GROQ_MODEL')) {
                if ([string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($name, 'Process'))) {
                    [Environment]::SetEnvironmentVariable($name, $null, 'Process')
                }
            }
        }
        $env:CATALOG_ADMIN_API_KEY = ''
        $env:HF_HUB_OFFLINE = '1'
        $env:TRANSFORMERS_OFFLINE = '1'
        $env:API_PROXY_TARGET = "http://127.0.0.1:$BackendPort"
        $env:VITE_LEGACY_APP_URL = ''
        $logRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('placementpilot-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $logRoot | Out-Null
        $backendArguments = @('-m', 'scripts.run_rehearsal_backend', '--port', "$BackendPort")
        if ($DisableAI) { $backendArguments += '--disable-ai' }
        $children += Start-Process -FilePath $pythonPath -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru `
            -ArgumentList $backendArguments `
            -RedirectStandardOutput (Join-Path $logRoot 'backend.log') -RedirectStandardError (Join-Path $logRoot 'backend-error.log')
        $children += Start-Process -FilePath $nodePath -WorkingDirectory (Join-Path $projectRoot 'frontend_web') -WindowStyle Hidden -PassThru `
            -ArgumentList @('node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--strictPort', '--port', "$FrontendPort") `
            -RedirectStandardOutput (Join-Path $logRoot 'frontend.log') -RedirectStandardError (Join-Path $logRoot 'frontend-error.log')
        $ready = $false
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            if ($children | Where-Object { $_.HasExited }) { throw "A service exited. Logs: $logRoot" }
            try {
                $health = Invoke-RestMethod "http://127.0.0.1:$FrontendPort/api/health" -TimeoutSec 1
                $page = Invoke-WebRequest "http://127.0.0.1:$FrontendPort/" -UseBasicParsing -TimeoutSec 1
                if ($health.status -eq 'ok' -and $page.StatusCode -eq 200) { $ready = $true; break }
            } catch { Start-Sleep -Milliseconds 500 }
        }
        if (!$ready) { throw "Services did not become ready. Logs: $logRoot" }
        Write-Host "Ready: http://127.0.0.1:$FrontendPort" -ForegroundColor Green
        Write-Host 'Keep this terminal open. Register a test student or sign in to an existing rehearsal account.'
        if ($DisableAI) { Write-Host 'External AI is disabled for this rehearsal.' }
        else { Write-Host 'AI Tutor uses existing backend Groq configuration.' }
        Write-Host "Logs: $logRoot"
        Read-Host 'Press Enter when finished to stop both services' | Out-Null
    } finally { Pop-Location }
} finally {
    foreach ($child in $children) {
        if (!$child.HasExited) { $child.Kill(); $child.WaitForExit() }
    }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name], 'Process')
    }
}
