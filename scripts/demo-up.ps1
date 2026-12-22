# Start the bot and the ngrok tunnel for a demo, check both, print the BOT_URL for Vercel.
# Needs NGROK_DOMAIN (your free static domain, no https://) in the environment or in the repo-root .env. Stop with Ctrl+C: both processes are stopped.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root ".env"
if (-not $env:NGROK_DOMAIN -and (Test-Path $envFile)) {
    # only this one line is read; no other key is loaded or printed
    $line = Select-String -Path $envFile -Pattern '^NGROK_DOMAIN=(.*)$' | Select-Object -First 1
    if ($line) { $env:NGROK_DOMAIN = $line.Matches[0].Groups[1].Value.Trim().Trim('"', "'").Trim() }
}
if (-not $env:NGROK_DOMAIN) { throw "Set NGROK_DOMAIN to your ngrok static domain (no https://), in your shell or in .env. See docs/DEMO-RUNBOOK.md." }
if (-not ((Test-Path $envFile) -and (Select-String -Path $envFile -Pattern '^BOT_PROXY_SECRET=.' -Quiet))) {
    Write-Warning "BOT_PROXY_SECRET is not set in .env: visitors will share one rate limit. See docs/DEMO-RUNBOOK.md."
}
# Phone calls need the stream address to be this tunnel. A variable set here beats .env (load_dotenv does not override), so .env needs no PUBLIC_BASE_URL.
$env:PUBLIC_BASE_URL = "https://$env:NGROK_DOMAIN"
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "No .venv at $py" }

function Wait-Health($url, $seconds) {
    $end = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $end) {
        # curl.exe (ships with Windows) falls back to IPv4 when IPv6 hangs; PowerShell 5.1's Invoke-WebRequest does not.
        # The header lets ngrok skip its browser warning page.
        if ((& curl.exe -s -o NUL -m 5 -w "%{http_code}" -H "ngrok-skip-browser-warning: 1" "$url/health") -eq "200") { return $true }
        Start-Sleep -Seconds 2
    }
    return $false
}

$bot = $null; $tunnel = $null
try {
    $bot = Start-Process $py -ArgumentList "-m", "uvicorn", "app.main:app", "--port", "8000" -WorkingDirectory $root -PassThru -NoNewWindow
    if (-not (Wait-Health "http://localhost:8000" 180)) { throw "Bot did not answer /health on localhost:8000 in 180 s (models load on start)." }
    Write-Host "Bot is up on localhost:8000"

    $ngLog = Join-Path $env:TEMP "vaanidesk-ngrok.log"
    $tunnel = Start-Process ngrok -ArgumentList "http", "--url=$env:NGROK_DOMAIN", "--log=$ngLog", "8000" -PassThru -NoNewWindow
    if (-not (Wait-Health "https://$env:NGROK_DOMAIN" 90)) {
        if (Test-Path $ngLog) { Write-Host "--- ngrok log (last lines) ---"; Get-Content $ngLog -Tail 8 }
        throw "/health did not answer through https://$env:NGROK_DOMAIN in 90 s. Read the ngrok log above (a login problem says so, e.g. ERR_NGROK_105; ERR_NGROK_108 means another ngrok session is open)."
    }
    Write-Host "Tunnel is up."
    Write-Host ""
    Write-Host "Set in Vercel (Project, Settings, Environment Variables), then redeploy once:"
    Write-Host "  BOT_URL=https://$env:NGROK_DOMAIN"
    Write-Host "  BOT_PROXY_SECRET=<the same value as in .env>"
    Write-Host "Phone calls: the bot uses https://$env:NGROK_DOMAIN for the stream address (set by this script). In the Plivo console the application's answer URL must be https://$env:NGROK_DOMAIN/answer (POST)."
    Write-Host ""
    Write-Host "Running. Ctrl+C to stop the bot and the tunnel."
    Wait-Process -Id $bot.Id
} finally {
    foreach ($p in $tunnel, $bot) { if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force } }
}
